import { useCallback, useEffect, useState } from "react";
import { api } from "./api";
import { ChatInput } from "./components/ChatInput";
import { ChatThread } from "./components/ChatThread";
import { Sidebar } from "./components/Sidebar";
import { useChatStream } from "./hooks/useChatStream";
import type { Approval, ChatSummary, Status } from "./types";

const SUGGESTIONS = [
  "service-for-agentic-work가 정상인지 확인해 줘",
  "최근 1시간 동안 agentic-work의 ERROR 로그를 유형별로 요약해 줘",
  "agentic_work AgentCore 런타임의 최근 오류와 지연을 알려 줘",
  "lambda-schedule-for-agentic-work 최근 실패 여부를 확인해 줘",
];

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [chats, setChats] = useState<ChatSummary[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [showArchived, setShowArchived] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const chat = useChatStream();

  const refreshChats = useCallback(async (archived: boolean) => {
    try {
      setChats(await api.listChats(archived));
    } catch (e) {
      setNotice(`대화 목록을 불러오지 못했습니다: ${(e as Error).message}`);
    }
  }, []);

  useEffect(() => {
    api
      .status()
      .then((s) => {
        setStatus(s);
        if (!s.configured) setNotice(`Agent Space가 없습니다. ${s.detail ?? ""}`);
        else void refreshChats(false);
      })
      .catch((e: Error) =>
        setNotice(`서버에 연결하지 못했습니다 (${e.message}). run.py가 출력한 ?token= 주소로 다시 여세요.`),
      );
  }, [refreshChats]);

  const newChat = useCallback(async (): Promise<string | null> => {
    try {
      const { executionId } = await api.createChat();
      chat.reset();
      setActiveId(executionId);
      setSidebarOpen(false);
      await refreshChats(showArchived);
      return executionId;
    } catch (e) {
      setNotice(`새 대화를 만들지 못했습니다: ${(e as Error).message}`);
      return null;
    }
  }, [chat, refreshChats, showArchived]);

  const send = useCallback(
    async (text: string, approval?: Approval) => {
      setNotice(null);
      const id = activeId ?? (await newChat());
      if (!id) return;
      await chat.send(id, text, approval);
      void refreshChats(showArchived);
    },
    [activeId, chat, newChat, refreshChats, showArchived],
  );

  const select = useCallback(
    async (id: string) => {
      setActiveId(id);
      setSidebarOpen(false);
      setNotice(null);
      await chat.loadHistory(id);
    },
    [chat],
  );

  const archive = useCallback(
    async (id: string, archived: boolean) => {
      try {
        await api.setArchived(id, archived);
        if (id === activeId) {
          setActiveId(null);
          chat.reset();
        }
        await refreshChats(showArchived);
      } catch (e) {
        setNotice(`보관 상태를 바꾸지 못했습니다: ${(e as Error).message}`);
      }
    },
    [activeId, chat, refreshChats, showArchived],
  );

  const toggleArchived = useCallback(
    (value: boolean) => {
      setShowArchived(value);
      void refreshChats(value);
    },
    [refreshChats],
  );

  const title = chats.find((c) => c.executionId === activeId)?.summary || (activeId ? "대화" : "새 대화");

  return (
    <div className="app-shell">
      <Sidebar
        status={status}
        chats={chats}
        activeId={activeId}
        open={sidebarOpen}
        showArchived={showArchived}
        busy={chat.busy}
        onClose={() => setSidebarOpen(false)}
        onNewChat={() => void newChat()}
        onSelect={(id) => void select(id)}
        onArchive={(id, archived) => void archive(id, archived)}
        onToggleArchived={toggleArchived}
      />
      <main className="main-panel">
        <ChatThread
          title={title}
          status={status}
          messages={chat.messages}
          busy={chat.busy}
          notice={notice}
          suggestions={SUGGESTIONS}
          onOpenSidebar={() => setSidebarOpen(true)}
          onSuggest={(t) => void send(t)}
          onApprove={(a) => void send(a.action === "APPROVED" ? "승인합니다." : "거절합니다.", a)}
        />
        <ChatInput
          disabled={!status?.configured}
          waiting={chat.busy}
          onSend={(t) => void send(t)}
          onStop={chat.stop}
        />
      </main>
    </div>
  );
}
