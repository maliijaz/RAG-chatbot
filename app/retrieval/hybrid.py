def reciprocal_rank_fusion(
    vector_results: list[dict],
    bm25_results: list[dict],
    k: int = 60,
) -> list[dict]:
    """
    Merge two ranked lists with Reciprocal Rank Fusion.

    RRF score: sum of 1/(k + rank) across all lists in which the item appears.
    Both lists are assumed to be sorted best-first (rank 1 = best).
    """
    scores: dict[str, float] = {}

    for rank, item in enumerate(vector_results, start=1):
        cid = item["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)

    for rank, item in enumerate(bm25_results, start=1):
        cid = item["chunk_id"]
        scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)

    return sorted(
        [{"chunk_id": cid, "rrf_score": score} for cid, score in scores.items()],
        key=lambda x: x["rrf_score"],
        reverse=True,
    )
