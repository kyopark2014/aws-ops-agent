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
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const chat = useChatStream();

  const refreshChats = useCallback(async () => {
    try {
      setChats(await api.listChats());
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
        else void refreshChats();
      })
      .catch((e: Error) =>
        setNotice(`서버에 연결하지 못했습니다 (${e.message}). run.py가 실행 중인지 확인하세요.`),
      );
  }, [refreshChats]);

  const newChat = useCallback(async (): Promise<string | null> => {
    try {
      const { executionId } = await api.createChat();
      chat.reset();
      setActiveId(executionId);
      setSidebarOpen(false);
      await refreshChats();
      return executionId;
    } catch (e) {
      setNotice(`새 대화를 만들지 못했습니다: ${(e as Error).message}`);
      return null;
    }
  }, [chat, refreshChats]);

  // A new chat is only a blank screen; the server-side chat is created lazily on the first message
  // (empty chats never show up in list-chats, so creating one here would be invisible and wasteful).
  const startBlank = useCallback(() => {
    chat.reset();
    setActiveId(null);
    setNotice(null);
    setSidebarOpen(false);
  }, [chat]);

  const send = useCallback(
    async (text: string, approval?: Approval) => {
      setNotice(null);
      const id = activeId ?? (await newChat());
      if (!id) return;
      await chat.send(id, text, approval);
      void refreshChats();
    },
    [activeId, chat, newChat, refreshChats],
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

  const title = chats.find((c) => c.executionId === activeId)?.summary || (activeId ? "대화" : "새 대화");

  return (
    <div className="app-shell">
      <Sidebar
        status={status}
        chats={chats}
        activeId={activeId}
        open={sidebarOpen}
        busy={chat.busy}
        onClose={() => setSidebarOpen(false)}
        onNewChat={startBlank}
        onSelect={(id) => void select(id)}
      />
      <main className="main-panel">
        <ChatThread
          title={title}
          status={status}
          messages={chat.messages}
          busy={chat.busy}
          loading={chat.loading}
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
