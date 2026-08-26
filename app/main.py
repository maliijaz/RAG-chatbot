import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.cache import query_cache
from app.config import settings
from app.conversations import ConversationStore
from app.generation.ollama_client import OllamaClient
from app.generation.prompt_builder import REFUSAL_MESSAGE
from app.ingestion.pipeline import IngestionPipeline
from app.models import (
    CitationSpan,
    ConversationDetail,
    ConversationListResponse,
    ConversationMeta,
    DeleteResponse,
    DocumentListResponse,
    DocumentMeta,
    IngestResponse,
    MessageOut,
    QueryRequest,
    RenameRequest,
    SSECitationsEvent,
    SSEConversationEvent,
    SSEDoneEvent,
    SSEErrorEvent,
    SSETextEvent,
    SourceResponse,
)
from app.retrieval import HybridSearchPipeline
from app.retrieval.bm25_index import BM25Index
from app.retrieval.embedder import Embedder
from app.retrieval.reranker import Reranker
from app.retrieval.vectorstore import VectorStore


# ── Shared application state ───────────────────────────────────────────────

class _State:
    embedder: Embedder
    vectorstore: VectorStore
    bm25_index: BM25Index
    reranker: Reranker
    search: HybridSearchPipeline
    ingestion: IngestionPipeline
    llm: OllamaClient
    conversations: ConversationStore


state = _State()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path("data/documents").mkdir(parents=True, exist_ok=True)
    settings.chroma_persist_path.mkdir(parents=True, exist_ok=True)

    print("Loading embedding model…", flush=True)
    state.embedder = Embedder()

    print("Connecting to ChromaDB…", flush=True)
    state.vectorstore = VectorStore()

    print("Loading cross-encoder reranker…", flush=True)
    state.reranker = Reranker()

    print("Loading BM25 index…", flush=True)
    state.bm25_index = BM25Index()
    if not state.bm25_index.load():
        all_data = state.vectorstore.collection.get(include=["documents"])
        if all_data["ids"]:
            state.bm25_index.build(all_data["ids"], all_data["documents"])
            state.bm25_index.save()

    state.search = HybridSearchPipeline(
        embedder=state.embedder,
        vectorstore=state.vectorstore,
        bm25_index=state.bm25_index,
        reranker=state.reranker,
    )
    state.ingestion = IngestionPipeline(
        embedder=state.embedder,
        vectorstore=state.vectorstore,
        bm25_index=state.bm25_index,
    )
    state.llm = OllamaClient()

    print("Opening conversation store…", flush=True)
    state.conversations = ConversationStore()

    print("Ready.", flush=True)
    yield


app = FastAPI(title="Sift", version="1.0.0", lifespan=lifespan)


# ── SSE helper ─────────────────────────────────────────────────────────────

def _sse(model) -> str:
    """Format a Pydantic model as a single SSE data line."""
    return f"data: {model.model_dump_json()}\n\n"


# ── Document management ────────────────────────────────────────────────────

@app.post("/api/documents/upload", response_model=IngestResponse)
async def upload_document(file: UploadFile = File(...)):
    allowed = {".pdf", ".docx", ".html", ".htm"}
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed:
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Allowed: {', '.join(sorted(allowed))}")

    content = await file.read()
    if len(content) > 50 * 1024 * 1024:
        raise HTTPException(413, "File exceeds the 50 MB limit.")

    save_path = Path("data/documents") / file.filename
    save_path.write_bytes(content)

    try:
        result = await asyncio.to_thread(state.ingestion.ingest, save_path, file.filename)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    except Exception as exc:
        raise HTTPException(500, f"Ingestion failed: {exc}")

    return result


@app.get("/api/documents", response_model=DocumentListResponse)
async def list_documents():
    docs = await asyncio.to_thread(state.vectorstore.list_documents)
    return DocumentListResponse(
        documents=[DocumentMeta(**d) for d in docs],
        total=len(docs),
    )


@app.delete("/api/documents/{doc_id}", response_model=DeleteResponse)
async def delete_document(doc_id: str):
    count = await asyncio.to_thread(state.ingestion.delete_document, doc_id)
    if count == 0:
        raise HTTPException(404, f"Document '{doc_id}' not found.")
    return DeleteResponse(
        doc_id=doc_id,
        chunks_deleted=count,
        message=f"Deleted {count} chunks for document '{doc_id}'.",
    )


@app.get("/api/source/{chunk_id}", response_model=SourceResponse)
async def get_source(chunk_id: str):
    data = await asyncio.to_thread(state.vectorstore.get_chunk_by_id, chunk_id)
    if not data:
        raise HTTPException(404, f"Chunk '{chunk_id}' not found.")
    meta = data["metadata"]
    return SourceResponse(
        chunk_id=chunk_id,
        doc_id=meta.get("doc_id", ""),
        filename=meta.get("filename", ""),
        page_or_section=meta.get("page_or_section") or None,
        text=data["text"],
    )


# ── Conversations ───────────────────────────────────────────────────────────

@app.post("/api/conversations", response_model=ConversationMeta)
async def create_conversation():
    return await asyncio.to_thread(state.conversations.create)


@app.get("/api/conversations", response_model=ConversationListResponse)
async def list_conversations():
    convos = await asyncio.to_thread(state.conversations.list)
    return ConversationListResponse(conversations=[ConversationMeta(**c) for c in convos])


@app.get("/api/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(conversation_id: str):
    data = await asyncio.to_thread(state.conversations.get, conversation_id)
    if data is None:
        raise HTTPException(404, f"Conversation '{conversation_id}' not found.")
    return ConversationDetail(
        **{k: v for k, v in data.items() if k != "messages"},
        messages=[MessageOut(**m) for m in data["messages"]],
    )


@app.patch("/api/conversations/{conversation_id}", response_model=ConversationMeta)
async def rename_conversation(conversation_id: str, request: RenameRequest):
    ok = await asyncio.to_thread(state.conversations.rename, conversation_id, request.title)
    if not ok:
        raise HTTPException(404, f"Conversation '{conversation_id}' not found.")
    data = await asyncio.to_thread(state.conversations.get, conversation_id)
    return ConversationMeta(**{k: v for k, v in data.items() if k != "messages"})


@app.delete("/api/conversations/{conversation_id}")
async def delete_conversation(conversation_id: str):
    ok = await asyncio.to_thread(state.conversations.delete, conversation_id)
    if not ok:
        raise HTTPException(404, f"Conversation '{conversation_id}' not found.")
    return {"conversation_id": conversation_id, "message": "Deleted."}


# ── Streaming query ────────────────────────────────────────────────────────

@app.post("/api/query/stream")
async def query_stream(request: QueryRequest):
    query = request.query
    conversation_id = request.conversation_id

    async def generate():
        nonlocal conversation_id

        # ── Resolve / create the conversation ──────────────────────────
        is_new = conversation_id is None
        if is_new:
            conv = state.conversations.create()
            conversation_id = conv["id"]
            yield _sse(SSEConversationEvent(conversation_id=conversation_id, title=conv["title"]))
            history: list[dict] = []
        else:
            conv_data = state.conversations.get(conversation_id)
            if conv_data is None:
                yield _sse(SSEErrorEvent(message=f"Conversation '{conversation_id}' not found."))
                return
            history = conv_data["messages"]

        state.conversations.add_message(conversation_id, "user", query)

        # ── Cache hit (first-turn questions only — context-free) ───────
        if not history:
            cached = query_cache.get(query)
            if cached:
                for i in range(0, len(cached["answer"]), 40):
                    yield _sse(SSETextEvent(delta=cached["answer"][i:i + 40]))
                if cached["citations"]:
                    cits = [CitationSpan(**c) for c in cached["citations"]]
                    yield _sse(SSECitationsEvent(citations=cits))
                yield _sse(SSEDoneEvent())
                state.conversations.add_message(
                    conversation_id, "assistant", cached["answer"], citations=cached["citations"],
                )
                return

        # ── Retrieval (runs synchronously — GPU models are not thread-safe) ──
        search_query = query
        if history:
            search_query = await state.llm.condense_query(query, history)
            print(f"[query] condensed follow-up: {search_query[:80]}", flush=True)

        print(f"[query] retrieving: {search_query[:80]}", flush=True)
        try:
            reranked, should_refuse = state.search.search(search_query)
        except Exception as exc:
            print(f"[query] retrieval error: {exc}", flush=True)
            yield _sse(SSEErrorEvent(message=f"Retrieval error: {exc}"))
            return

        print(f"[query] retrieved {len(reranked)} chunks, refuse={should_refuse}", flush=True)

        if should_refuse:
            yield _sse(SSETextEvent(delta=REFUSAL_MESSAGE))
            yield _sse(SSEDoneEvent())
            state.conversations.add_message(conversation_id, "assistant", REFUSAL_MESSAGE, refused=True)
            return

        # ── Stream from Ollama ──────────────────────────────────────────
        full_parts: list[str] = []
        all_citations: list[dict] = []

        print("[query] streaming from Ollama…", flush=True)
        async for event_dict in state.llm.stream_answer(query, reranked, history):
            raw = event_dict["data"]
            yield f"data: {raw}\n\n"
            try:
                evt = json.loads(raw)
                t = evt.get("type")
                if t == "text_delta":
                    full_parts.append(evt.get("delta", ""))
                elif t == "citations":
                    all_citations.extend(evt.get("citations", []))
            except (json.JSONDecodeError, KeyError):
                pass

        print("[query] stream done", flush=True)
        answer = "".join(full_parts)
        state.conversations.add_message(conversation_id, "assistant", answer, citations=all_citations or None)
        if not history:
            query_cache.set(query, answer, all_citations)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",      # disable nginx buffering if behind a proxy
            "Connection": "keep-alive",
        },
    )


# ── Frontend (built React app) ───────────────────────────────────────────────

app.mount("/assets", StaticFiles(directory="frontend/dist/assets"), name="assets")


@app.get("/{full_path:path}", response_class=HTMLResponse)
async def serve_frontend(full_path: str):
    return FileResponse("frontend/dist/index.html")
