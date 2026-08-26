import type { ConversationDetail, ConversationMeta, DocumentMeta, SourceResponse, StreamEvent } from "./types";

async function asJson<T>(resp: Response): Promise<T> {
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error((data as { detail?: string }).detail || resp.statusText);
  }
  return data as T;
}

export async function listConversations(): Promise<ConversationMeta[]> {
  const resp = await fetch("/api/conversations");
  const data = await asJson<{ conversations: ConversationMeta[] }>(resp);
  return data.conversations;
}

export async function getConversation(id: string): Promise<ConversationDetail> {
  const resp = await fetch(`/api/conversations/${encodeURIComponent(id)}`);
  return asJson<ConversationDetail>(resp);
}

export async function renameConversation(id: string, title: string): Promise<ConversationMeta> {
  const resp = await fetch(`/api/conversations/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  });
  return asJson<ConversationMeta>(resp);
}

export async function deleteConversation(id: string): Promise<void> {
  const resp = await fetch(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (!resp.ok) {
    const data = await resp.json().catch(() => ({}));
    throw new Error((data as { detail?: string }).detail || resp.statusText);
  }
}

export async function listDocuments(): Promise<{ documents: DocumentMeta[]; total: number }> {
  const resp = await fetch("/api/documents");
  return asJson(resp);
}

export async function uploadDocument(file: File): Promise<{ filename: string; chunks_created: number }> {
  const fd = new FormData();
  fd.append("file", file);
  const resp = await fetch("/api/documents/upload", { method: "POST", body: fd });
  return asJson(resp);
}

export async function deleteDocument(docId: string): Promise<void> {
  const resp = await fetch(`/api/documents/${encodeURIComponent(docId)}`, { method: "DELETE" });
  if (!resp.ok) {
    const data = await resp.json().catch(() => ({}));
    throw new Error((data as { detail?: string }).detail || resp.statusText);
  }
}

export async function fetchSource(chunkId: string): Promise<SourceResponse> {
  const resp = await fetch(`/api/source/${encodeURIComponent(chunkId)}`);
  return asJson<SourceResponse>(resp);
}

export async function* streamQuery(
  query: string,
  conversationId: string | null,
  signal: AbortSignal,
): AsyncGenerator<StreamEvent> {
  const resp = await fetch("/api/query/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, conversation_id: conversationId }),
    signal,
  });

  if (!resp.ok || !resp.body) {
    const data = await resp.json().catch(() => ({}));
    throw new Error((data as { detail?: string }).detail || resp.statusText);
  }

  const reader = resp.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop() ?? "";

    for (const part of parts) {
      const line = part.trim();
      if (!line.startsWith("data:")) continue;
      const raw = line.slice(5).trim();
      try {
        yield JSON.parse(raw) as StreamEvent;
      } catch {
        // ignore malformed lines
      }
    }
  }
}
