import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Approval, Message } from "../types";

interface Props {
  message: Message;
  onApprove?: (approval: Approval) => void;
}

// Agent answers can quote log lines, so render Markdown only: react-markdown does not
// render raw HTML (no rehype-raw), links open in a new tab without referrer or opener.
const markdownComponents = {
  a: ({ href, children }: { href?: string; children?: React.ReactNode }) => (
    <a href={href} target="_blank" rel="noopener noreferrer nofollow">
      {children}
    </a>
  ),
};

export function MessageBubble({ message, onApprove }: Props) {
  const { role, text, error, usage, approval, pending, steps, thinking } = message;

  if (role === "user") {
    return (
      <div className="message-row user">
        <div className="message-bubble">{text}</div>
      </div>
    );
  }

  return (
    <div className="message-row assistant">
      {steps && steps.length > 0 && (
        <ul className="step-list" aria-label="에이전트가 수행한 작업">
          {steps.map((s, i) => (
            <li key={i} className={`step step-${s.kind}`}>
              <span aria-hidden="true">{s.kind === "skill" ? "📘" : "🔧"}</span>
              <span>{s.label}</span>
            </li>
          ))}
        </ul>
      )}
      {pending && (
        <div className="streaming-indicator" aria-label="Thinking">
          <span>{text ? "작성 중" : "조사 중"}</span>
          <span className="thinking-ellipsis" aria-hidden="true" />
        </div>
      )}
      {thinking && !pending && (
        <details className="thinking-details">
          <summary>에이전트의 사고 과정</summary>
          <p>{thinking}</p>
        </details>
      )}
      {text && (
        <div className="message-bubble">
          <ReactMarkdown remarkPlugins={[[remarkGfm, { singleTilde: false }]]} components={markdownComponents}>
            {text}
          </ReactMarkdown>
        </div>
      )}
      {error && (
        <div className="message-error" role="alert">
          {error}
        </div>
      )}
      {approval && !pending && onApprove && (
        <div className="approval-row">
          <button
            type="button"
            className="approval-btn approve"
            onClick={() => onApprove({ ...approval, action: "APPROVED" })}
          >
            승인
          </button>
          <button type="button" className="approval-btn" onClick={() => onApprove({ ...approval, action: "REJECTED" })}>
            거절
          </button>
        </div>
      )}
      {usage && !pending && (
        <div className="message-meta">
          토큰 입력 {usage.inputTokens ?? "?"} · 출력 {usage.outputTokens ?? "?"}
        </div>
      )}
    </div>
  );
}
