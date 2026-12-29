import { BrandTitle } from "./BrandTitle";
import { useTheme } from "../hooks/useTheme";
import type { ChatSummary, Status } from "../types";

interface Props {
  status: Status | null;
  chats: ChatSummary[];
  activeId: string | null;
  open: boolean;
  busy: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onSelect: (id: string) => void;
}

function chatLabel(c: ChatSummary): string {
  if (c.summary) return c.summary;
  const d = new Date(c.createdAt);
  return Number.isNaN(d.getTime()) ? c.executionId.slice(0, 8) : d.toLocaleString();
}

export function Sidebar({
  status,
  chats,
  activeId,
  open,
  busy,
  onClose,
  onNewChat,
  onSelect,
}: Props) {
  const { theme, setTheme } = useTheme();

  return (
    <>
      <div className="sidebar-backdrop" hidden={!open} onClick={onClose} aria-hidden="true" />
      <aside className={`sidebar${open ? " sidebar-panel-open" : ""}`}>
        <div className="sidebar-header">
          <div className="brand-row">
            <span className="brand">
              <BrandTitle title="Ops Agent" />
            </span>
            <button type="button" className="sidebar-close-btn" onClick={onClose} aria-label="사이드바 닫기">
              ✕
            </button>
          </div>
          {status?.configured && (
            <div className="sidebar-meta" title={status.agentSpaceId}>
              Space {status.agentSpaceId?.slice(0, 8)}… · {status.region}
            </div>
          )}
        </div>

        <button type="button" className="new-task-btn" onClick={onNewChat} disabled={busy || !status?.configured}>
          <span aria-hidden="true">＋</span>
          <span>새 대화</span>
        </button>

        <div className="task-list">
          {chats.length === 0 && <div className="sidebar-meta">대화가 없습니다.</div>}
          {chats.map((c) => (
            <div key={c.executionId} className={`task-row${c.executionId === activeId ? " active" : ""}`}>
              <button type="button" className="task-item" onClick={() => onSelect(c.executionId)} disabled={busy}>
                <span className="task-item-label">{chatLabel(c)}</span>
              </button>
            </div>
          ))}
        </div>

        <div className="sidebar-footer">
          <button
            type="button"
            className="sidebar-menu-btn"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            title={theme === "dark" ? "라이트 모드로 전환" : "다크 모드로 전환"}
          >
            Appearance
          </button>
        </div>
      </aside>
    </>
  );
}
