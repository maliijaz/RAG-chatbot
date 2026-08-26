import { useEffect, useRef, useState } from "react";
import type { ChatMessage, CitationSpan } from "../types";
import MessageBubble from "./MessageBubble";

interface Props {
  messages: ChatMessage[];
  isStreaming: boolean;
  onSend: (query: string) => void;
  onShowSource: (citation: CitationSpan) => void;
}

export default function ChatView({ messages, isStreaming, onSend, onShowSource }: Props) {
  const [input, setInput] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, isStreaming]);

  const isWaitingForFirstToken =
    isStreaming && (messages.length === 0 || messages[messages.length - 1].role === "user");

  const submit = () => {
    if (!input.trim() || isStreaming) return;
    onSend(input);
    setInput("");
    if (textareaRef.current) textareaRef.current.style.height = "auto";
  };

  return (
    <div className="chat-wrapper">
      <div className="chat-scroll" ref={scrollRef}>
        {messages.length === 0 && !isStreaming ? (
          <div className="empty-state">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" strokeWidth={1.5}>
              <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
            </svg>
            <p>Upload documents using <strong>Manage Documents</strong>, then ask anything about them.</p>
          </div>
        ) : (
          <>
            {messages.map(m => (
              <MessageBubble key={m.id} message={m} onShowSource={onShowSource} />
            ))}
            {isWaitingForFirstToken && (
              <div className="message assistant">
                <div className="avatar">AI</div>
                <div className="bubble-wrap">
                  <div className="bubble">
                    <div className="typing"><span></span><span></span><span></span></div>
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      <div className="input-bar">
        <textarea
          id="query-input"
          ref={textareaRef}
          rows={1}
          placeholder="Ask a question about your documents…"
          value={input}
          disabled={isStreaming}
          onChange={e => {
            setInput(e.target.value);
            const el = e.target;
            el.style.height = "auto";
            el.style.height = Math.min(el.scrollHeight, 140) + "px";
          }}
          onKeyDown={e => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
        />
        <button id="send-btn" onClick={submit} disabled={isStreaming} title="Send">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2}>
            <line x1="22" y1="2" x2="11" y2="13" />
            <polygon points="22 2 15 22 11 13 2 9 22 2" />
          </svg>
        </button>
      </div>
    </div>
  );
}
