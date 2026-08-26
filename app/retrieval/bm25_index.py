import pickle
from pathlib import Path

from rank_bm25 import BM25Okapi

from app.config import settings

_BM25_PICKLE = Path(settings.chroma_persist_dir) / "bm25_index.pkl"


class BM25Index:
    """
    In-memory BM25 index backed by rank_bm25.
    Persisted to disk as a pickle of (chunk_ids, texts) so the heavy
    BM25Okapi object (which isn't reliably picklable across versions)
    is rebuilt from raw data on every cold start.
    """

    def __init__(self) -> None:
        self._index: BM25Okapi | None = None
        self._chunk_ids: list[str] = []
        self._texts: list[str] = []

    # ── Build / update ──────────────────────────────────────────────────

    def build(self, chunk_ids: list[str], texts: list[str]) -> None:
        self._chunk_ids = list(chunk_ids)
        self._texts = list(texts)
        tokenized = [t.lower().split() for t in texts]
        self._index = BM25Okapi(tokenized)

    def add_chunks(self, chunk_ids: list[str], texts: list[str]) -> None:
        self._chunk_ids.extend(chunk_ids)
        self._texts.extend(texts)
        self.build(self._chunk_ids, self._texts)

    def remove_document(self, doc_id: str) -> None:
        pairs = [
            (cid, t)
            for cid, t in zip(self._chunk_ids, self._texts)
            if not cid.startswith(doc_id)
        ]
        if pairs:
            ids, texts = zip(*pairs)
            self.build(list(ids), list(texts))
        else:
            self._index = None
            self._chunk_ids = []
            self._texts = []

    # ── Query ────────────────────────────────────────────────────────────

    def query(self, query_text: str, top_k: int) -> list[dict]:
        if self._index is None or not self._chunk_ids:
            return []
        tokens = query_text.lower().split()
        scores = self._index.get_scores(tokens)
        top_indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]
        return [
            {"chunk_id": self._chunk_ids[i], "score": float(scores[i]), "rank": rank + 1}
            for rank, i in enumerate(top_indices)
            if scores[i] > 0
        ]

    # ── Persistence ──────────────────────────────────────────────────────

    def save(self, path: Path = _BM25_PICKLE) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump({"chunk_ids": self._chunk_ids, "texts": self._texts}, f)

    def load(self, path: Path = _BM25_PICKLE) -> bool:
        if not path.exists():
            return False
        with open(path, "rb") as f:
            data = pickle.load(f)
        self.build(data["chunk_ids"], data["texts"])
        return True
