export interface CitationSpan {
  citation_index: number;
  chunk_id: string;
  doc_id: string;
  filename: string;
  page_or_section: string | null;
  cited_text: string;
}

export type Role = "user" | "assistant";

export interface ChatMessage {
  id: string;
  role: Role;
  content: string;
  citations: CitationSpan[] | null;
  refused: boolean;
  isError?: boolean;
}

export const REFUSAL_MESSAGE = "I cannot answer this question based on the provided documents.";

export interface ConversationMeta {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ConversationDetail extends ConversationMeta {
  messages: ChatMessage[];
}

export interface DocumentMeta {
  doc_id: string;
  filename: string;
  file_type: string;
  total_chunks: number;
  ingested_at: string;
}

export interface SourceResponse {
  chunk_id: string;
  doc_id: string;
  filename: string;
  page_or_section: string | null;
  text: string;
}

export type StreamEvent =
  | { type: "text_delta"; delta: string }
  | { type: "citations"; citations: CitationSpan[] }
  | { type: "error"; message: string }
  | { type: "done" }
  | { type: "conversation"; conversation_id: string; title: string };
