import type { Approval, ChatSummary, JournalRecord, Status, StreamEvent } from "./types";

// The server requires this header on every state-changing request (CSRF guard).
const CSRF_HEADER = { "X-Requested-With": "ops-agent-ui" };

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  const headers: Record<string, string> = { ...CSRF_HEADER };
  if (init.body) headers["Content-Type"] = "application/json";
  const res = await fetch(path, { credentials: "same-origin", ...init, headers });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
    } catch {
      // body was not json
    }
    throw new ApiError(res.status, detail);
  }
  return res;
}

export const api = {
  async status(): Promise<Status> {
    return (await request("/api/status")).json();
  },

  async listChats(archived: boolean): Promise<ChatSummary[]> {
    const data = (await (await request(`/api/chats?archived=${archived}`)).json()) as {
      chats: ChatSummary[];
    };
    return data.chats;
  },

  async createChat(): Promise<{ executionId: string }> {
    return (await request("/api/chats", { method: "POST" })).json();
  },

  async setArchived(executionId: string, archived: boolean): Promise<void> {
    await request(`/api/chats/${encodeURIComponent(executionId)}`, {
      method: "PATCH",
      body: JSON.stringify({ archived }),
    });
  },

  async history(executionId: string): Promise<JournalRecord[]> {
    const data = (await (
      await request(`/api/chats/${encodeURIComponent(executionId)}/history`)
    ).json()) as { records: JournalRecord[] };
    return data.records;
  },

  /** POST then read the text/event-stream body (EventSource cannot POST). */
  async *send(
    executionId: string,
    content: string,
    approval?: Approval,
    signal?: AbortSignal,
  ): AsyncGenerator<StreamEvent> {
    const body: Record<string, unknown> = { content };
    if (approval) body.approval = approval;
    const res = await request(`/api/chats/${encodeURIComponent(executionId)}/send`, {
      method: "POST",
      body: JSON.stringify(body),
      signal,
    });
    if (!res.body) return;

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let idx: number;
      while ((idx = buffer.indexOf("\n\n")) !== -1) {
        const frame = buffer.slice(0, idx);
        buffer = buffer.slice(idx + 2);
        let event = "message";
        const data: string[] = [];
        for (const line of frame.split("\n")) {
          if (line.startsWith("event:")) event = line.slice(6).trim();
          else if (line.startsWith("data:")) data.push(line.slice(5).trim());
        }
        if (!data.length) continue;
        try {
          yield { event, data: JSON.parse(data.join("\n")) as Record<string, unknown> };
        } catch {
          // skip a malformed frame
        }
      }
    }
  },
};
