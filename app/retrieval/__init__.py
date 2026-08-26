from app.retrieval.embedder import Embedder
from app.retrieval.vectorstore import VectorStore
from app.retrieval.bm25_index import BM25Index
from app.retrieval.reranker import Reranker
from app.retrieval.hybrid import reciprocal_rank_fusion
from app.config import settings


class HybridSearchPipeline:
    """Orchestrates vector search + BM25 + RRF fusion + cross-encoder rerank."""

    def __init__(
        self,
        embedder: Embedder,
        vectorstore: VectorStore,
        bm25_index: BM25Index,
        reranker: Reranker,
    ) -> None:
        self.embedder = embedder
        self.vectorstore = vectorstore
        self.bm25 = bm25_index
        self.reranker = reranker

    def search(
        self,
        query: str,
        vector_top_k: int | None = None,
        bm25_top_k: int | None = None,
        rerank_top_n: int | None = None,
    ) -> tuple[list[dict], bool]:
        """
        Run full hybrid retrieval.

        Returns (ranked_chunks, should_refuse).
        should_refuse is True when the corpus is empty or no chunk clears
        the minimum relevance threshold.
        """
        vk = vector_top_k or settings.vector_top_k
        bk = bm25_top_k or settings.bm25_top_k
        rn = rerank_top_n or settings.rerank_top_n

        q_vec = self.embedder.embed_query(query).tolist()
        vector_results = self.vectorstore.query(q_vec, top_k=vk)
        bm25_results = self.bm25.query(query, top_k=bk)

        if not vector_results and not bm25_results:
            return [], True

        fused = reciprocal_rank_fusion(vector_results, bm25_results, k=settings.rrf_k)

        # Build text lookup (vector results already carry text)
        text_by_id: dict[str, dict] = {r["chunk_id"]: r for r in vector_results}
        for item in fused:
            cid = item["chunk_id"]
            if cid not in text_by_id:
                fetched = self.vectorstore.get_chunk_by_id(cid)
                if fetched:
                    text_by_id[cid] = fetched

        candidates = []
        for item in fused:
            cid = item["chunk_id"]
            if cid in text_by_id:
                entry = text_by_id[cid]
                candidates.append({
                    "chunk_id": cid,
                    "text": entry.get("text", ""),
                    "metadata": entry.get("metadata", {}),
                    "rrf_score": item["rrf_score"],
                })

        reranked = self.reranker.rerank(query, candidates, top_n=rn)

        if not reranked:
            return [], True

        best_score = reranked[0].get("rerank_score", -999.0)
        should_refuse = best_score < settings.min_rerank_score

        return reranked, should_refuse
