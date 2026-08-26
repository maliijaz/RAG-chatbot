import torch
import numpy as np
from sentence_transformers import CrossEncoder

RERANKER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class Reranker:
    """
    Cross-encoder reranker. Scores (query, passage) pairs jointly.
    Outputs raw logits — higher means more relevant.
    """

    def __init__(self, model_name: str = RERANKER_MODEL) -> None:
        self._model = CrossEncoder(model_name, max_length=512, device=_DEVICE)

    def rerank(self, query: str, chunks: list[dict], top_n: int) -> list[dict]:
        """
        Score all (query, chunk_text) pairs and return the top_n by score.
        Each input dict gets a 'rerank_score' field added.
        """
        if not chunks:
            return []

        pairs = [(query, c["text"]) for c in chunks]
        scores: np.ndarray = self._model.predict(pairs, show_progress_bar=False)

        for chunk, score in zip(chunks, scores):
            chunk["rerank_score"] = float(score)

        return sorted(chunks, key=lambda c: c["rerank_score"], reverse=True)[:top_n]
