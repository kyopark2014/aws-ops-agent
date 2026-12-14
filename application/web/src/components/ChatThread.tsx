import { useEffect, useRef } from "react";
import type { Approval, Message, Status } from "../types";
import { MessageBubble } from "./MessageBubble";

interface Props {
  title: string;
  status: Status | null;
  messages: Message[];
  busy: boolean;
  loading: boolean;
  notice: string | null;
  suggestions: string[];
  onOpenSidebar: () => void;
  onSuggest: (text: string) => void;
  onApprove: (approval: Approval) => void;
}

export function ChatThread({
  title,
  status,
  messages,
  busy,
  loading,
  notice,
  suggestions,
  onOpenSidebar,
  onSuggest,
  onApprove,
}: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  const lastIndex = messages.length - 1;

  return (
    <>
      <header className="main-header">
        <button type="button" className="menu-btn" onClick={onOpenSidebar} aria-label="사이드바 열기">
          ☰
        </button>
        <span className="main-header-title">{title}</span>
      </header>
      {notice && (
        <div className="notice" role="status">
          {notice}
        </div>
      )}
      <div className="chat-scroll">
        <div className="chat-thread">
          {loading && (
            <div className="chat-messages-loading" role="status" aria-live="polite">
              <div className="sync-progress-spinner" aria-hidden="true" />
              <p>메시지를 불러오는 중…</p>
            </div>
          )}
          {!loading && messages.length === 0 && (
            <div className="empty-state">
              <h2>내 시스템의 운영 상태를 물어보세요</h2>
              <p>
                ECS 서비스, AgentCore 런타임, Lambda, CloudWatch 로그를 근거로 에이전트가 조사해서 답합니다.
              </p>
              {status?.configured && (
                <div className="suggestions">
                  {suggestions.map((s) => (
                    <button key={s} type="button" className="suggestion-btn" disabled={busy} onClick={() => onSuggest(s)}>
                      {s}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
          {!loading && messages.map((m, i) => (
            <MessageBubble key={m.id} message={m} onApprove={i === lastIndex ? onApprove : undefined} />
          ))}
          <div ref={bottomRef} />
        </div>
      </div>
    </>
  );
}
