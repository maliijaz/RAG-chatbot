import torch
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"

_DEVICE = "cuda" if torch.cuda.is_available() else "cpu"


class Embedder:
    """Thin wrapper around SentenceTransformer. Loaded once at startup."""

    def __init__(self, model_name: str = MODEL_NAME) -> None:
        self._model = SentenceTransformer(model_name, device=_DEVICE)

    def embed_texts(self, texts: list[str], batch_size: int = 128) -> np.ndarray:
        return self._model.encode(
            texts,
            batch_size=batch_size,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_texts([query])[0]
