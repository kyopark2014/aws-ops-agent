import { useTheme } from "../hooks/useTheme";
import type { ChatSummary, Status } from "../types";

interface Props {
  status: Status | null;
  chats: ChatSummary[];
  activeId: string | null;
  open: boolean;
  showArchived: boolean;
  busy: boolean;
  onClose: () => void;
  onNewChat: () => void;
  onSelect: (id: string) => void;
  onArchive: (id: string, archived: boolean) => void;
  onToggleArchived: (value: boolean) => void;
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
  showArchived,
  busy,
  onClose,
  onNewChat,
  onSelect,
  onArchive,
  onToggleArchived,
}: Props) {
  const { theme, setTheme } = useTheme();

  return (
    <>
      <div className="sidebar-backdrop" hidden={!open} onClick={onClose} aria-hidden="true" />
      <aside className={`sidebar${open ? " sidebar-panel-open" : ""}`}>
        <div className="sidebar-header">
          <div className="brand-row">
            <span className="brand">Ops Agent</span>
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

        <div className="section-label">{showArchived ? "보관된 대화" : "대화"}</div>
        <div className="task-list">
          {chats.length === 0 && <div className="sidebar-meta">대화가 없습니다.</div>}
          {chats.map((c) => (
            <div key={c.executionId} className={`task-row${c.executionId === activeId ? " active" : ""}`}>
              <button type="button" className="task-item" onClick={() => onSelect(c.executionId)} disabled={busy}>
                <span className="task-item-label">{chatLabel(c)}</span>
              </button>
              <div className="task-actions">
                <button
                  type="button"
                  className="task-action-btn"
                  onClick={() => onArchive(c.executionId, !showArchived)}
                  disabled={busy}
                >
                  {showArchived ? "복원" : "보관"}
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="sidebar-footer">
          <label className="sidebar-check">
            <input type="checkbox" checked={showArchived} onChange={(e) => onToggleArchived(e.target.checked)} />
            보관된 대화 보기
          </label>
          <button
            type="button"
            className="sidebar-menu-btn"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
          >
            {theme === "dark" ? "라이트 모드" : "다크 모드"}
          </button>
        </div>
      </aside>
    </>
  );
}
