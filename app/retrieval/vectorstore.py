import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import settings as app_settings
from app.models import Chunk


class VectorStore:
    """ChromaDB wrapper. Each chunk is stored with its full metadata."""

    def __init__(self) -> None:
        self._client = chromadb.PersistentClient(
            path=str(app_settings.chroma_persist_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=app_settings.chroma_collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add_chunks(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        self._collection.upsert(
            ids=[c.chunk_id for c in chunks],
            embeddings=embeddings,
            documents=[c.text for c in chunks],
            metadatas=[{
                "doc_id": c.doc_id,
                "filename": c.filename,
                "file_type": c.file_type,
                "chunk_index": c.chunk_index,
                "page_or_section": c.page_or_section or "",
                "ingested_at": c.ingested_at,
                "char_count": len(c.text),
            } for c in chunks],
        )

    def query(self, query_embedding: list[float], top_k: int) -> list[dict]:
        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, max(self._collection.count(), 1)),
            include=["documents", "metadatas", "distances"],
        )
        return [
            {
                "chunk_id": result["ids"][0][i],
                "text": result["documents"][0][i],
                "metadata": result["metadatas"][0][i],
                "distance": result["distances"][0][i],
            }
            for i in range(len(result["ids"][0]))
        ]

    def delete_document(self, doc_id: str) -> int:
        existing = self._collection.get(where={"doc_id": doc_id})
        count = len(existing["ids"])
        if count > 0:
            self._collection.delete(where={"doc_id": doc_id})
        return count

    def list_documents(self) -> list[dict]:
        all_meta = self._collection.get(include=["metadatas"])["metadatas"]
        seen: dict[str, dict] = {}
        for m in all_meta:
            did = m["doc_id"]
            if did not in seen:
                seen[did] = {
                    "doc_id": did,
                    "filename": m["filename"],
                    "file_type": m.get("file_type", ""),
                    "ingested_at": m.get("ingested_at", ""),
                    "total_chunks": 0,
                }
            seen[did]["total_chunks"] += 1
        return list(seen.values())

    def get_chunk_by_id(self, chunk_id: str) -> dict | None:
        result = self._collection.get(
            ids=[chunk_id],
            include=["documents", "metadatas"],
        )
        if not result["ids"]:
            return None
        return {
            "chunk_id": chunk_id,
            "text": result["documents"][0],
            "metadata": result["metadatas"][0],
        }

    @property
    def collection(self):
        return self._collection
