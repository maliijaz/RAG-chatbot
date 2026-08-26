import { useCallback, useEffect, useRef, useState } from "react";
import { getConversation, listDocuments } from "./api";
import ChatView from "./components/ChatView";
import DocumentModal from "./components/DocumentModal";
import Sidebar from "./components/Sidebar";
import SourcePanel from "./components/SourcePanel";
import Toast from "./components/Toast";
import { useChat } from "./hooks/useChat";
import { useConversations } from "./hooks/useConversations";
import type { ChatMessage, CitationSpan } from "./types";

const ACTIVE_ID_KEY = "sift-active-conversation";

export default function App() {
  const { conversations, upsert, touch, rename, remove } = useConversations();
  const [activeId, setActiveId] = useState<string | null>(() => localStorage.getItem(ACTIVE_ID_KEY));
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [docCount, setDocCount] = useState(0);
  const [modalOpen, setModalOpen] = useState(false);
  const [sourceCitation, setSourceCitation] = useState<CitationSpan | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const toastTimer = useRef<ReturnType<typeof setTimeout> | null>(null);

  const showToast = useCallback((message: string) => {
    setToast(message);
    if (toastTimer.current) clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => setToast(null), 3000);
  }, []);

  const selectConversation = useCallback(async (id: string) => {
    setActiveId(id);
    localStorage.setItem(ACTIVE_ID_KEY, id);
    try {
      const detail = await getConversation(id);
      setMessages(detail.messages);
    } catch {
      setMessages([]);
    }
  }, []);

  const newChat = useCallback(() => {
    setActiveId(null);
    setMessages([]);
    localStorage.removeItem(ACTIVE_ID_KEY);
  }, []);

  const handleConversationCreated = useCallback(
    (id: string, title: string) => {
      setActiveId(id);
      localStorage.setItem(ACTIVE_ID_KEY, id);
      upsert(id, title);
    },
    [upsert],
  );

  const { isStreaming, send } = useChat(activeId, setMessages, handleConversationCreated, touch);

  useEffect(() => {
    const stored = localStorage.getItem(ACTIVE_ID_KEY);
    if (stored) selectConversation(stored);
    listDocuments()
      .then(d => setDocCount(d.total))
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleDelete = useCallback(
    async (id: string) => {
      await remove(id);
      if (id === activeId) newChat();
    },
    [remove, activeId, newChat],
  );

  return (
    <div className="app">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={selectConversation}
        onNewChat={newChat}
        onRename={rename}
        onDelete={handleDelete}
      />
      <div className="main">
        <header>
          <div>
            <h1>Sift</h1>
            <div className="subtitle">
              {docCount === 0 ? "No documents loaded" : `${docCount} document${docCount === 1 ? "" : "s"} loaded`}
            </div>
          </div>
          <button className="btn-manage" onClick={() => setModalOpen(true)}>Manage Documents</button>
        </header>
        <div className="layout">
          <ChatView messages={messages} isStreaming={isStreaming} onSend={send} onShowSource={setSourceCitation} />
          <SourcePanel citation={sourceCitation} onClose={() => setSourceCitation(null)} />
        </div>
      </div>

      {modalOpen && (
        <DocumentModal
          onClose={() => setModalOpen(false)}
          onDocCountChange={setDocCount}
          onToast={showToast}
        />
      )}
      <Toast message={toast} />
    </div>
  );
}
