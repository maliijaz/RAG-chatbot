import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.ingestion.chunker import RecursiveCharacterTextSplitter, build_chunks
from app.ingestion.parsers import get_parser
from app.models import IngestResponse
from app.config import settings


class IngestionPipeline:

    def __init__(self, embedder, vectorstore, bm25_index) -> None:
        self.embedder = embedder
        self.vectorstore = vectorstore
        self.bm25 = bm25_index
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )

    def ingest(self, file_path: Path, original_filename: str) -> IngestResponse:
        """
        Parse → chunk → embed → index one document.
        Invalidates the query cache after ingestion.
        """
        from app.cache import query_cache

        doc_id = str(uuid.uuid4())
        ingested_at = datetime.now(timezone.utc).isoformat()
        file_type = file_path.suffix.lstrip(".").lower()

        parser = get_parser(file_path)
        raw_pages = parser.parse(file_path)

        if not raw_pages:
            raise ValueError(f"No text could be extracted from '{original_filename}'.")

        chunks = build_chunks(raw_pages, doc_id, original_filename, file_type, ingested_at, self.splitter)

        if not chunks:
            raise ValueError(f"'{original_filename}' produced no chunks after splitting.")

        texts = [c.text for c in chunks]
        embeddings = self.embedder.embed_texts(texts).tolist()

        self.vectorstore.add_chunks(chunks, embeddings)
        self.bm25.add_chunks([c.chunk_id for c in chunks], texts)
        self.bm25.save()
        query_cache.clear_all()

        return IngestResponse(
            doc_id=doc_id,
            filename=original_filename,
            chunks_created=len(chunks),
            message=f"Successfully ingested '{original_filename}'.",
        )

    def delete_document(self, doc_id: str) -> int:
        from app.cache import query_cache

        count = self.vectorstore.delete_document(doc_id)
        self.bm25.remove_document(doc_id)
        self.bm25.save()
        query_cache.clear_all()
        return count
