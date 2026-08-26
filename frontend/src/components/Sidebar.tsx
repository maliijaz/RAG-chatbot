import { useState } from "react";
import type { ConversationMeta } from "../types";

interface Props {
  conversations: ConversationMeta[];
  activeId: string | null;
  onSelect: (id: string) => void;
  onNewChat: () => void;
  onRename: (id: string, title: string) => void;
  onDelete: (id: string) => void;
}

export default function Sidebar({ conversations, activeId, onSelect, onNewChat, onRename, onDelete }: Props) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");

  const startEdit = (c: ConversationMeta) => {
    setEditingId(c.id);
    setDraft(c.title);
  };

  const commitEdit = () => {
    if (editingId && draft.trim()) {
      onRename(editingId, draft.trim());
    }
    setEditingId(null);
  };

  return (
    <div className="sidebar">
      <div className="sidebar-header">
        <button className="btn-new-chat" onClick={onNewChat}>+ New Chat</button>
      </div>
      <div className="convo-list">
        {conversations.length === 0 && <div className="no-convos">No conversations yet.</div>}
        {conversations.map(c => (
          <div
            key={c.id}
            className={`convo-item${c.id === activeId ? " active" : ""}`}
            onClick={() => editingId !== c.id && onSelect(c.id)}
          >
            {editingId === c.id ? (
              <input
                className="convo-title-input"
                value={draft}
                autoFocus
                onClick={e => e.stopPropagation()}
                onChange={e => setDraft(e.target.value)}
                onBlur={commitEdit}
                onKeyDown={e => {
                  if (e.key === "Enter") commitEdit();
                  if (e.key === "Escape") setEditingId(null);
                }}
              />
            ) : (
              <span className="convo-title" title={c.title}>{c.title}</span>
            )}
            <div className="convo-actions">
              <button
                title="Rename"
                onClick={e => {
                  e.stopPropagation();
                  startEdit(c);
                }}
              >
                ✎
              </button>
              <button
                title="Delete"
                onClick={e => {
                  e.stopPropagation();
                  if (confirm(`Delete "${c.title}"? This cannot be undone.`)) onDelete(c.id);
                }}
              >
                ×
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
