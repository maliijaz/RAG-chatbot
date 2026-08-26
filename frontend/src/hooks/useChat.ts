import { useCallback, useState, type Dispatch, type SetStateAction } from "react";
import { streamQuery } from "../api";
import { REFUSAL_MESSAGE, type ChatMessage } from "../types";

export function useChat(
  conversationId: string | null,
  setMessages: Dispatch<SetStateAction<ChatMessage[]>>,
  onConversationCreated: (id: string, title: string) => void,
  onConversationTouched: (id: string) => void,
) {
  const [isStreaming, setIsStreaming] = useState(false);

  const send = useCallback(
    async (query: string) => {
      const trimmed = query.trim();
      if (!trimmed || isStreaming) return;

      setMessages(prev => [
        ...prev,
        { id: crypto.randomUUID(), role: "user", content: trimmed, citations: null, refused: false },
      ]);
      setIsStreaming(true);

      const assistantId = crypto.randomUUID();
      let assistantAdded = false;
      let fullText = "";
      let activeConvId = conversationId;

      try {
        for await (const evt of streamQuery(trimmed, activeConvId, new AbortController().signal)) {
          if (evt.type === "conversation") {
            activeConvId = evt.conversation_id;
            onConversationCreated(evt.conversation_id, evt.title);
          } else if (evt.type === "text_delta") {
            fullText += evt.delta;
            const refused = fullText === REFUSAL_MESSAGE;
            if (!assistantAdded) {
              assistantAdded = true;
              setMessages(prev => [
                ...prev,
                { id: assistantId, role: "assistant", content: fullText, citations: null, refused },
              ]);
            } else {
              setMessages(prev =>
                prev.map(m => (m.id === assistantId ? { ...m, content: fullText, refused } : m)),
              );
            }
          } else if (evt.type === "citations") {
            setMessages(prev =>
              prev.map(m => (m.id === assistantId ? { ...m, citations: evt.citations } : m)),
            );
          } else if (evt.type === "error") {
            setMessages(prev => [
              ...prev,
              {
                id: crypto.randomUUID(),
                role: "assistant",
                content: evt.message,
                citations: null,
                refused: false,
                isError: true,
              },
            ]);
          } else if (evt.type === "done") {
            break;
          }
        }
        if (activeConvId) onConversationTouched(activeConvId);
      } catch (err) {
        const message = err instanceof Error ? err.message : "Network error";
        setMessages(prev => [
          ...prev,
          {
            id: crypto.randomUUID(),
            role: "assistant",
            content: `Error: ${message}`,
            citations: null,
            refused: false,
            isError: true,
          },
        ]);
      } finally {
        setIsStreaming(false);
      }
    },
    [conversationId, isStreaming, onConversationCreated, onConversationTouched, setMessages],
  );

  return { isStreaming, send };
}
