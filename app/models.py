from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class DocumentMeta(BaseModel):
    doc_id: str
    filename: str
    file_type: str
    total_chunks: int
    ingested_at: str


class IngestResponse(BaseModel):
    doc_id: str
    filename: str
    chunks_created: int
    message: str


class DeleteResponse(BaseModel):
    doc_id: str
    chunks_deleted: int
    message: str


class Chunk(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    file_type: str = ""
    page_or_section: Optional[str] = None
    text: str
    chunk_index: int
    ingested_at: str = ""


class CitationSpan(BaseModel):
    citation_index: int
    chunk_id: str
    doc_id: str
    filename: str
    page_or_section: Optional[str] = None
    cited_text: str


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = None


class QueryResponse(BaseModel):
    answer: str
    citations: list[CitationSpan]
    refused: bool = False


class SSEEventType(str, Enum):
    TEXT_DELTA = "text_delta"
    CITATIONS = "citations"
    ERROR = "error"
    DONE = "done"
    CONVERSATION = "conversation"


class SSETextEvent(BaseModel):
    type: SSEEventType = SSEEventType.TEXT_DELTA
    delta: str


class SSECitationsEvent(BaseModel):
    type: SSEEventType = SSEEventType.CITATIONS
    citations: list[CitationSpan]


class SSEErrorEvent(BaseModel):
    type: SSEEventType = SSEEventType.ERROR
    message: str


class SSEDoneEvent(BaseModel):
    type: SSEEventType = SSEEventType.DONE


class SSEConversationEvent(BaseModel):
    type: SSEEventType = SSEEventType.CONVERSATION
    conversation_id: str
    title: str


class DocumentListResponse(BaseModel):
    documents: list[DocumentMeta]
    total: int


class SourceResponse(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    page_or_section: Optional[str] = None
    text: str


class ConversationMeta(BaseModel):
    id: str
    title: str
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    citations: Optional[list[CitationSpan]] = None
    refused: bool = False
    created_at: str


class ConversationDetail(ConversationMeta):
    messages: list[MessageOut]


class ConversationListResponse(BaseModel):
    conversations: list[ConversationMeta]


class RenameRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
