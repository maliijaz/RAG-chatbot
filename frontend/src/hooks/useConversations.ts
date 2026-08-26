import { useCallback, useEffect, useState } from "react";
import { deleteConversation, listConversations, renameConversation } from "../api";
import type { ConversationMeta } from "../types";

export function useConversations() {
  const [conversations, setConversations] = useState<ConversationMeta[]>([]);
  const [loaded, setLoaded] = useState(false);

  const refresh = useCallback(async () => {
    const list = await listConversations();
    setConversations(list);
    return list;
  }, []);

  useEffect(() => {
    refresh().finally(() => setLoaded(true));
  }, [refresh]);

  const upsert = useCallback((id: string, title: string) => {
    setConversations(prev => {
      const now = new Date().toISOString();
      const existing = prev.find(c => c.id === id);
      const entry: ConversationMeta = existing
        ? { ...existing, title, updated_at: now }
        : { id, title, created_at: now, updated_at: now };
      const rest = prev.filter(c => c.id !== id);
      return [entry, ...rest];
    });
  }, []);

  const touch = useCallback((id: string) => {
    setConversations(prev => {
      const existing = prev.find(c => c.id === id);
      if (!existing) return prev;
      const rest = prev.filter(c => c.id !== id);
      return [{ ...existing, updated_at: new Date().toISOString() }, ...rest];
    });
  }, []);

  const rename = useCallback(async (id: string, title: string) => {
    const updated = await renameConversation(id, title);
    setConversations(prev => prev.map(c => (c.id === id ? updated : c)));
  }, []);

  const remove = useCallback(async (id: string) => {
    await deleteConversation(id);
    setConversations(prev => prev.filter(c => c.id !== id));
  }, []);

  return { conversations, loaded, refresh, upsert, touch, rename, remove };
}
