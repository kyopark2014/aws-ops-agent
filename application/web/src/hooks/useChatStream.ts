import { useCallback, useRef, useState } from "react";
import { api } from "../api";
import type { Approval, JournalRecord, Message, StreamEvent, Step } from "../types";

let counter = 0;
const newId = () => `m${Date.now().toString(36)}${(counter++).toString(36)}`;

/**
 * Journal records, as returned by a live Agent Space: `content` is a JSON string like
 *   {"role":"user"|"assistant","content":[{"text":"..."} | {"type":"tool_use",...} | {"type":"tool_result",...}]}
 * Tool calls and results are also records, so only plain text parts are shown, and
 * the "final_response" record repeats the last assistant "message" (shown once).
 */
function parseRecord(r: JournalRecord): { role: "user" | "assistant"; text: string; type: string } | null {
  let obj: unknown = r.content;
  if (typeof obj === "string") {
    try {
      obj = JSON.parse(obj);
    } catch {
      return null;
    }
  }
  if (!obj || typeof obj !== "object") return null;
  const rec = obj as { role?: unknown; content?: unknown };
  if (rec.role !== "user" && rec.role !== "assistant") return null;
  if (!Array.isArray(rec.content)) return null;
  const text = rec.content
    .filter((p): p is { text: string; type?: string } => !!p && typeof (p as { text?: unknown }).text === "string")
    .filter((p) => !p.type || p.type === "text")
    .map((p) => p.text)
    .join("\n\n")
    .trim();
  return text ? { role: rec.role, text, type: r.recordType } : null;
}

/** Rebuild a conversation: user turns, then the agent's final answer (interim narration dropped). */
export function messagesFromRecords(records: JournalRecord[]): Message[] {
  const out: Message[] = [];
  let interim: Message | null = null;
  for (const r of records) {
    const p = parseRecord(r);
    if (!p) continue;
    if (p.role === "user") {
      interim = null;
      out.push({ id: r.recordId || newId(), role: "user", text: p.text });
    } else if (p.type === "final_response") {
      // The answer: replace the interim message of this turn if there is one.
      if (interim) out.splice(out.indexOf(interim), 1);
      interim = null;
      out.push({ id: r.recordId || newId(), role: "assistant", text: p.text });
    } else if (p.type === "message") {
      if (interim) out.splice(out.indexOf(interim), 1);
      interim = { id: r.recordId || newId(), role: "assistant", text: p.text };
      out.push(interim);
    }
  }
  return out;
}

function str(value: unknown): string | undefined {
  return typeof value === "string" ? value : undefined;
}

/**
 * Block types seen in the real event stream (verified against a live Agent Space):
 *   thinking, thinking_duration   model reasoning (shown collapsed, never as the answer)
 *   text                          interim narration between steps
 *   load_skill, tool_summary      tool activity: "<title>{json}{json}" -> shown as a step
 *   context_usage                 internal bookkeeping JSON (hidden)
 *   final_response                the answer
 *   chat_title                    suggested title (hidden)
 * Unknown types are ignored so a new block type cannot leak raw JSON into the chat.
 */
const STEP_TYPES = new Set(["load_skill", "tool_summary"]);

/** Tool blocks arrive as "<human title>{...tool_call json}{...tool_result json}". */
function stepFrom(type: string, raw: string): Step {
  const brace = raw.indexOf("{");
  const title = (brace === -1 ? raw : raw.slice(0, brace)).trim();
  const label = title || (type === "load_skill" ? "가이드 확인" : "도구 실행");
  return { kind: type === "load_skill" ? "skill" : "tool", label };
}

export function useChatStream() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const loadingIdRef = useRef<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const patchLast = useCallback((patch: (m: Message) => Message) => {
    setMessages((prev) => {
      if (!prev.length) return prev;
      const next = prev.slice();
      next[next.length - 1] = patch(next[next.length - 1]);
      return next;
    });
  }, []);

  const loadHistory = useCallback(async (executionId: string) => {
    loadingIdRef.current = executionId;
    setMessages([]);
    setLoading(true);
    try {
      const loaded = messagesFromRecords(await api.history(executionId));
      // A newer selection may have started meanwhile: only the latest one may write.
      if (loadingIdRef.current === executionId) setMessages(loaded);
    } catch (e) {
      if (loadingIdRef.current === executionId) {
        setMessages([
          { id: newId(), role: "assistant", text: "", error: `이력을 불러오지 못했습니다: ${(e as Error).message}` },
        ]);
      }
    } finally {
      if (loadingIdRef.current === executionId) setLoading(false);
    }
  }, []);

  const reset = useCallback(() => {
    abortRef.current?.abort();
    loadingIdRef.current = null;
    setLoading(false);
    setMessages([]);
    setBusy(false);
  }, []);

  const stop = useCallback(() => abortRef.current?.abort(), []);

  const send = useCallback(
    async (executionId: string, text: string, approval?: Approval) => {
      const content = text.trim();
      if (!content) return;
      const controller = new AbortController();
      abortRef.current = controller;
      setBusy(true);
      setMessages((prev) => [
        ...prev,
        { id: newId(), role: "user", text: content },
        { id: newId(), role: "assistant", text: "", pending: true, steps: [] },
      ]);

      // Per block index: its type and the text accumulated so far.
      const types = new Map<number, string>();
      const buffers = new Map<number, string>();
      let interim = "";
      let finalText = "";

      const idx = (d: Record<string, unknown>) => (typeof d.index === "number" ? d.index : 0);

      const shownText = () => (finalText || interim).trim();

      const handle = (ev: StreamEvent) => {
        const d = ev.data;
        if (ev.event === "contentBlockStart") {
          types.set(idx(d), str(d.type) ?? "unknown");
        } else if (ev.event === "contentBlockDelta") {
          const delta = d.delta as { textDelta?: { text?: string }; jsonDelta?: { partialJson?: string } } | undefined;
          const piece = delta?.textDelta?.text ?? delta?.jsonDelta?.partialJson;
          if (!piece) return;
          const i = idx(d);
          const type = types.get(i);
          buffers.set(i, (buffers.get(i) ?? "") + piece);
          if (type === "text") {
            // Interim narration: show it while the agent works, replaced by the final answer.
            interim = [...types.entries()]
              .filter(([, t]) => t === "text")
              .map(([k]) => buffers.get(k) ?? "")
              .join("\n\n");
            if (!finalText) patchLast((m) => ({ ...m, text: shownText() }));
          } else if (type === "final_response") {
            finalText = buffers.get(i) ?? "";
            patchLast((m) => ({ ...m, text: shownText() }));
          }
        } else if (ev.event === "contentBlockStop") {
          const i = idx(d);
          const type = types.get(i) ?? str(d.type) ?? "unknown";
          const full = buffers.get(i) ?? str(d.text) ?? "";
          if (type === "final_response" && full) {
            finalText = full;
            patchLast((m) => ({ ...m, text: shownText() }));
          } else if (type === "thinking" && full) {
            patchLast((m) => ({ ...m, thinking: full }));
          } else if (STEP_TYPES.has(type)) {
            const step = stepFrom(type, full);
            patchLast((m) => ({ ...m, steps: [...(m.steps ?? []), step] }));
          } else if (type === "chat_title" && full) {
            patchLast((m) => ({ ...m, title: full.trim() }));
          }
        } else if (ev.event === "responseCompleted") {
          const usage = d.usage as { inputTokens?: number; outputTokens?: number } | undefined;
          patchLast((m) => ({ ...m, usage }));
        } else if (ev.event === "responseFailed" || ev.event === "error") {
          const code = str(d.errorCode) ?? str(d.code) ?? "오류";
          const msg = str(d.errorMessage) ?? str(d.message) ?? "";
          patchLast((m) => ({ ...m, error: `${code}: ${msg}` }));
        } else if (d.interruptId || d.approvalId) {
          // The agent is asking for approval before acting.
          patchLast((m) => ({
            ...m,
            approval: {
              toolUseId: str(d.toolUseId),
              interruptId: str(d.interruptId),
              approvalId: str(d.approvalId),
            },
          }));
        }
      };

      try {
        for await (const ev of api.send(executionId, content, approval, controller.signal)) handle(ev);
      } catch (e) {
        if ((e as Error).name !== "AbortError") patchLast((m) => ({ ...m, error: (e as Error).message }));
      } finally {
        patchLast((m) => ({ ...m, pending: false }));
        setBusy(false);
        abortRef.current = null;
      }
    },
    [patchLast],
  );

  return { messages, busy, loading, send, stop, reset, loadHistory };
}
