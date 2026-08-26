# Sift

A fast, accurate document Q&A chatbot. Upload PDFs, Word documents, or HTML pages and ask questions in natural language. Answers are grounded in your documents with clickable inline citations — no hallucination, no guessing.

## Features

- **Multi-format ingestion** — PDF, DOCX, HTML with semantic chunking
- **Hybrid retrieval** — vector similarity search + BM25 keyword search, merged via Reciprocal Rank Fusion, then re-ranked by a cross-encoder
- **Grounded answers** — the LLM only uses retrieved context; refuses with a clear message when documents don't cover the topic
- **Inline citations** — every answer cites `[1]`, `[2]` sources; click any badge to view the exact passage highlighted in context
- **Multi-turn conversations** — a sidebar of persisted chats; follow-up questions ("what year was it published?") are automatically rewritten into standalone search queries using the conversation history
- **Streaming** — tokens appear as they're generated; responses start in under a second
- **Caching** — repeated first-turn questions are answered from cache in ~5ms
- **Fully local** — all ML models run on your GPU; LLM runs via Ollama; no API keys, no data leaves your machine
- **One-command startup** — `docker compose up --build` runs the entire stack, including the LLM — no separate installs

## Architecture

```
Upload PDF / DOCX / HTML
         │
    ┌────▼────┐
    │ Parser  │  PyMuPDF · python-docx · BeautifulSoup
    └────┬────┘
         │ RawPages
    ┌────▼────┐
    │ Chunker │  Recursive text splitter (512 tok / 100 overlap)
    └────┬────┘
         │ Chunks
    ┌────┴──────────────────┐
    │ Embedder              │  all-MiniLM-L6-v2 (GPU)
    │ ChromaDB (cosine)     │  vector store
    │ BM25 index            │  keyword index
    └───────────────────────┘

Query ──► Embed ──► Vector search (top 20)
                ├─► BM25 search    (top 20)
                └─► RRF fusion ──► Cross-encoder rerank (top 5, GPU)
                                         │
                              ┌──────────▼──────────┐
                              │ Refuse if no match   │
                              │ or Ollama LLM stream │
                              └──────────┬──────────┘
                                         │ SSE stream
                              Chat UI  ◄─┘  (citations extracted from [n] markers)
```

## Stack

| Layer | Technology |
|---|---|
| LLM | [Ollama](https://ollama.com) — `mistral:7b-instruct` (default, configurable) |
| Embeddings | `all-MiniLM-L6-v2` via sentence-transformers (GPU) |
| Vector store | ChromaDB (persistent, cosine similarity) |
| Keyword search | rank-bm25 (in-memory, pickled to disk) |
| Hybrid fusion | Reciprocal Rank Fusion (k=60) |
| Re-ranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` (GPU) |
| Backend | FastAPI + uvicorn + sse-starlette |
| Frontend | React + TypeScript + Vite |
| Conversation storage | SQLite (`data/conversations.db`) |
| Caching | cachetools TTLCache (5-minute TTL, invalidated on document change) |

## Quick Start

The only requirement is [Docker](https://docs.docker.com/get-docker/). No Python, no Node, no separate Ollama install — everything runs in containers.

```bash
git clone https://github.com/maliijaz/Sift.git
cd Sift
docker compose up --build
```

Then open **http://localhost:8000**. That's it — one command.

Behind the scenes, this builds the frontend and backend, starts a bundled Ollama container, and automatically pulls the default LLM (`mistral:7b-instruct`, ~4.4 GB) before the app comes up — so the very first run will sit at "pulling model…" for a few minutes depending on your connection. Every run after that is fast, since the model, the embedding/reranker models, and your documents all persist in Docker volumes.

This default setup runs the LLM on CPU for zero-setup portability, which is slower than a native GPU install. If you already have [Ollama](https://ollama.com) installed natively with a GPU, point the app at it instead: in `docker-compose.yml`, delete the `ollama` and `ollama-pull` services and the `app` service's `depends_on`, then change `OLLAMA_BASE_URL` under `app.environment` to `http://host.docker.internal:11434/v1` (on Linux, use your host's LAN IP, or add `extra_hosts: ["host.docker.internal:host-gateway"]`).

## Manual Setup

Only needed if you're not using Docker — e.g. for local development with hot reload, or a native GPU install without Docker's virtualization overhead.

### Requirements

- Python 3.10+
- Node.js 20+ (only needed to build the frontend)
- NVIDIA GPU with CUDA (CPU fallback works but is slower)
- [Ollama](https://ollama.com) installed and running

### 1. Install Ollama and pull a model

Download Ollama from [ollama.com](https://ollama.com), then pull the default model (~4 GB):

```bash
ollama pull mistral:7b-instruct
```

Ollama runs automatically in the background on `http://localhost:11434`.

Other supported models (change `OLLAMA_MODEL` in `.env`):

```bash
ollama pull llama3.2:3b        # faster, smaller
ollama pull qwen2.5:7b         # strong multilingual
ollama pull llama3.1:8b        # good all-rounder
```

### 2. Install Python dependencies

```bash
# GPU (recommended) — install CUDA PyTorch first to avoid the CPU build
pip install torch --index-url https://download.pytorch.org/whl/cu128
pip install -r requirements.txt
```

CPU-only (slower inference):

```bash
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

### 3. Configure

```bash
copy .env.example .env
```

The defaults work out of the box. Edit `.env` only if you need to change the model or ports:

```env
OLLAMA_MODEL=mistral:7b-instruct   # any model you've pulled with ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
PORT=8000
```

### 4. Build the frontend

```bash
cd frontend
npm install
npm run build
cd ..
```

This produces `frontend/dist`, which FastAPI serves at `/`. For frontend development with hot reload instead, run `npm run dev` in `frontend/` (proxies `/api` to `http://localhost:8000`) alongside the backend.

### 5. Start the server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

On first start, the sentence-transformer models (~175 MB total) download automatically to `~/.cache`.

Open **http://localhost:8000** in your browser.

## Usage

### Web UI

1. Click **+ New Chat** in the sidebar, or continue an existing conversation
2. Click **Manage Documents** → drag-and-drop or click to upload files (PDF, DOCX, HTML, up to 50 MB each)
3. Wait for the ingestion confirmation (shows chunk count)
4. Type a question in the chat box and press Enter or click Send — follow-up questions in the same conversation automatically use the prior turns as context
5. Click any `[n] filename — section` badge under an answer to open the source panel with the cited passage highlighted
6. Rename or delete conversations from the sidebar; the last-open conversation is restored on reload

### CLI ingestion (bulk)

Ingest files without starting the web server:

```bash
python scripts/ingest_cli.py path/to/document.pdf another.docx
```

### API

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/documents/upload` | Upload a document (multipart/form-data) |
| `GET` | `/api/documents` | List all ingested documents |
| `DELETE` | `/api/documents/{doc_id}` | Delete a document and its chunks |
| `GET` | `/api/source/{chunk_id}` | Fetch a specific chunk (for citation panel) |
| `POST` | `/api/query/stream` | Ask a question (SSE streaming response) |
| `POST` | `/api/conversations` | Create a new (empty) conversation |
| `GET` | `/api/conversations` | List conversations, most recently active first |
| `GET` | `/api/conversations/{id}` | Fetch a conversation with its full message history |
| `PATCH` | `/api/conversations/{id}` | Rename a conversation |
| `DELETE` | `/api/conversations/{id}` | Delete a conversation and its messages |

Interactive API docs: **http://localhost:8000/docs**

### SSE event format

The `/api/query/stream` endpoint streams newline-delimited JSON events. `conversation_id` is optional in the request body — omit it to start a new conversation, in which case the very first event tells you its id:

```
data: {"type": "conversation", "conversation_id": "...", "title": "New conversation"}
data: {"type": "text_delta", "delta": "The report states..."}
data: {"type": "text_delta", "delta": " revenues increased [1]."}
data: {"type": "citations", "citations": [{"citation_index": 1, "chunk_id": "...", "filename": "report.pdf", "page_or_section": "page 4", "cited_text": "..."}]}
data: {"type": "done"}
```

If no relevant documents are found:

```
data: {"type": "text_delta", "delta": "I cannot answer this question based on the provided documents."}
data: {"type": "done"}
```

## Configuration reference

All settings in `.env` (see `.env.example` for the full list):

| Variable | Default | Description |
|---|---|---|
| `OLLAMA_MODEL` | `mistral:7b-instruct` | Any model pulled via `ollama pull` |
| `OLLAMA_BASE_URL` | `http://localhost:11434/v1` | Ollama API base URL |
| `CHUNK_SIZE` | `512` | Approximate tokens per chunk |
| `CHUNK_OVERLAP` | `100` | Token overlap between consecutive chunks |
| `VECTOR_TOP_K` | `20` | Candidates from vector search |
| `BM25_TOP_K` | `20` | Candidates from BM25 search |
| `RERANK_TOP_N` | `5` | Final chunks passed to the LLM |
| `MIN_RERANK_SCORE` | `-5.0` | Cross-encoder logit threshold for refusal |
| `QUERY_CACHE_TTL` | `300` | Cache entry lifetime in seconds |
| `MAX_HISTORY_MESSAGES` | `10` | Prior turns (5 exchanges) included as chat context for follow-up questions |

## Project structure

```
Sift/
├── app/
│   ├── main.py                  # FastAPI app, routes, startup
│   ├── config.py                # Settings from .env
│   ├── models.py                # Pydantic request/response models
│   ├── cache.py                 # TTL query cache
│   ├── conversations/
│   │   └── store.py             # SQLite-backed conversation/message storage
│   ├── ingestion/
│   │   ├── parsers.py           # PDF, DOCX, HTML parsers
│   │   ├── chunker.py           # Recursive text splitter
│   │   └── pipeline.py          # Ingest orchestrator
│   ├── retrieval/
│   │   ├── __init__.py          # HybridSearchPipeline
│   │   ├── embedder.py          # SentenceTransformer wrapper (GPU)
│   │   ├── vectorstore.py       # ChromaDB wrapper
│   │   ├── bm25_index.py        # BM25 index with disk persistence
│   │   ├── hybrid.py            # Reciprocal Rank Fusion
│   │   └── reranker.py          # CrossEncoder wrapper (GPU)
│   └── generation/
│       ├── ollama_client.py     # Streams from Ollama, extracts citations, condenses follow-ups
│       └── prompt_builder.py    # Numbered context blocks + history + system prompt
├── frontend/                    # React + TypeScript + Vite app
│   ├── src/
│   │   ├── components/          # Sidebar, ChatView, SourcePanel, DocumentModal, ...
│   │   ├── hooks/                # useConversations, useChat (SSE streaming)
│   │   ├── api.ts, types.ts, App.tsx, main.tsx
│   │   └── styles.css
│   └── dist/                    # Built output, served by FastAPI (git-ignored)
├── scripts/
│   └── ingest_cli.py            # Bulk ingestion from the command line
├── data/
│   ├── documents/               # Uploaded raw files
│   ├── vectorstore/             # ChromaDB + BM25 index (auto-created)
│   └── conversations.db         # Conversation/message history (auto-created)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .env.example
└── .env
```

## How citations work

Retrieved chunks are numbered in the system prompt as `[1]`, `[2]`, … `[n]`. The LLM is instructed to cite inline using these markers. After the stream completes, the server parses all `[n]` occurrences, maps them back to chunk metadata (filename, page/section), and sends a single `citations` SSE event. The frontend renders clickable badges; clicking one fetches the full chunk text from `/api/source/{chunk_id}` and highlights the cited passage.

## Refusal policy

Three layers prevent hallucination:

1. **Empty index** — if no documents have been ingested, refuse immediately
2. **Rerank score threshold** — if the best cross-encoder score is below `MIN_RERANK_SCORE` (`-5.0`), refuse without calling the LLM
3. **LLM grounding instruction** — the system prompt explicitly instructs the model to reply with the exact phrase `"I cannot answer this question based on the provided documents."` when the provided context is insufficient

## Performance

Typical latency on RTX 4060 with Ollama running `mistral:7b-instruct` natively (a manual, GPU setup). The default `docker compose up` Quick Start runs everything CPU-only, so expect first-token latency in the several-seconds range instead of the sub-second numbers below — use the manual GPU setup, or point Docker at a native GPU Ollama install (see Quick Start), for the numbers here.

| Step | Time |
|---|---|
| Query embedding (GPU) | ~3 ms |
| ChromaDB cosine search | ~30 ms |
| BM25 search | ~10 ms |
| Cross-encoder rerank 20→5 (GPU) | ~20 ms |
| Ollama first token | ~400–900 ms |
| **Total to first token** | **~500 ms–1 s** |
| Cache hit (first-turn questions only) | ~5 ms |
| Follow-up query condensing (extra LLM round-trip, non-streaming) | ~200–500 ms |

Follow-up questions in an existing conversation pay one extra non-streaming Ollama call to rewrite the question into a standalone search query before retrieval, so they start slightly slower than a fresh conversation's first question. They also aren't cache-eligible, since the answer depends on conversation context.

## Known limitations

- **Upload filenames aren't sanitized.** `/api/documents/upload` saves files under their original filename; a crafted filename could in principle write outside `data/documents/`. Not exploitable by a well-behaved browser upload, but worth fixing before exposing this beyond trusted local use.
- **Deleting a document doesn't delete its raw file.** It's removed from the vector store and BM25 index, but the original upload stays in `data/documents/`.
- **No automated test suite.** All verification so far has been manual (curl + browser).
