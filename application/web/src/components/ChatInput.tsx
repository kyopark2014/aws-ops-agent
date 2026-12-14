import { useRef, useState, type KeyboardEvent } from "react";

interface Props {
  disabled: boolean;
  waiting: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
}

const MAX_CHARS = 8000;

export function ChatInput({ disabled, waiting, onSend, onStop }: Props) {
  const [text, setText] = useState("");
  const composingRef = useRef(false);
  const areaRef = useRef<HTMLTextAreaElement>(null);

  function submit() {
    const value = text.trim();
    if (!value || disabled || waiting) return;
    onSend(value);
    setText("");
    if (areaRef.current) areaRef.current.style.height = "auto";
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Korean IME: Enter that confirms a composition must not send (keyCode 229 on some browsers).
    if (e.key !== "Enter" || e.shiftKey) return;
    if (e.nativeEvent.isComposing || composingRef.current || e.keyCode === 229) return;
    e.preventDefault();
    submit();
  }

  function autoGrow(el: HTMLTextAreaElement) {
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }

  return (
    <div className="chat-input-area">
      <div className="chat-input-wrap">
        <textarea
          ref={areaRef}
          className="chat-input"
          rows={1}
          value={text}
          maxLength={MAX_CHARS}
          disabled={disabled}
          placeholder="예: service-for-agentic-work 상태와 최근 1시간 오류를 요약해 줘"
          onChange={(e) => {
            setText(e.target.value);
            autoGrow(e.target);
          }}
          onKeyDown={onKeyDown}
          onCompositionStart={() => {
            composingRef.current = true;
          }}
          onCompositionEnd={() => {
            composingRef.current = false;
          }}
        />
        <div className="chat-input-toolbar">
          <span className="chat-input-hint">에이전트가 일한 시간만큼 과금됩니다 · Shift+Enter 줄바꿈</span>
          {waiting ? (
            <button type="button" className="chat-send-btn" onClick={onStop} aria-label="중지" title="중지">
              ■
            </button>
          ) : (
            <button
              type="button"
              className="chat-send-btn"
              onClick={submit}
              disabled={disabled || !text.trim()}
              aria-label="보내기"
              title="보내기"
            >
              ↑
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
