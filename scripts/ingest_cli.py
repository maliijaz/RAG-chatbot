"""
Bulk-ingest one or more documents without starting the web server.

Usage:
    python scripts/ingest_cli.py path/to/file.pdf [another.docx ...]
"""
import sys
from pathlib import Path

# Make project root importable
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import settings
from app.retrieval.embedder import Embedder
from app.retrieval.vectorstore import VectorStore
from app.retrieval.bm25_index import BM25Index
from app.ingestion.pipeline import IngestionPipeline


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python scripts/ingest_cli.py <file> [<file> ...]")
        sys.exit(1)

    paths = [Path(a) for a in sys.argv[1:]]
    missing = [p for p in paths if not p.exists()]
    if missing:
        for p in missing:
            print(f"Not found: {p}")
        sys.exit(1)

    Path("data/documents").mkdir(parents=True, exist_ok=True)
    settings.chroma_persist_path.mkdir(parents=True, exist_ok=True)

    print("Loading models…")
    embedder = Embedder()
    vectorstore = VectorStore()
    bm25 = BM25Index()
    bm25.load()

    pipeline = IngestionPipeline(embedder, vectorstore, bm25)

    for path in paths:
        print(f"Ingesting: {path.name}")
        try:
            result = pipeline.ingest(path, path.name)
            print(f"  ✓ {result.chunks_created} chunks — doc_id: {result.doc_id}")
        except Exception as exc:
            print(f"  ✗ Failed: {exc}")


if __name__ == "__main__":
    main()
