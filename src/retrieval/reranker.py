"""Reranker service protocol and lightweight local FlashRank cross-encoder."""

from typing import Protocol

from src.retrieval.schemas import RankedCandidate


class RerankerService(Protocol):
    """Structural interface for pairwise query-passage cross-encoder rerankers."""

    def rerank(
        self,
        query: str,
        candidates: list[RankedCandidate],
        top_k: int,
    ) -> list[RankedCandidate]:
        """Rerank fused candidates by pairwise relevance to `query`.

        Args:
            query: User search query.
            candidates: Candidate chunks from hybrid fusion.
            top_k: Maximum number of top reranked candidates to return.

        Returns:
            Candidates annotated with `rerank_score`, sorted descending.
        """
        ...


class FlashRankReranker:
    """Lazy-loading local CPU reranker powered by FlashRank (`ms-marco-TinyBERT-L-2-v2`)."""

    def __init__(self, model_name: str = "ms-marco-TinyBERT-L-2-v2") -> None:
        """Initialize reranker settings without loading ONNX weights yet.

        Args:
            model_name: FlashRank model name (4 MB quantized cross-encoder by default).
        """
        self.model_name = model_name
        self._ranker = None

    def _get_ranker(self):
        """Lazily create the underlying `flashrank.Ranker` instance."""
        if self._ranker is None:
            from flashrank import Ranker

            self._ranker = Ranker(model_name=self.model_name)
        return self._ranker

    def rerank(
        self,
        query: str,
        candidates: list[RankedCandidate],
        top_k: int = 5,
    ) -> list[RankedCandidate]:
        """Score query-passage pairs locally with FlashRank and return the top-k chunks.

        Args:
            query: User search query.
            candidates: Fused candidate records.
            top_k: Maximum number of candidates to return.

        Returns:
            Top `top_k` candidates with `rerank_score` populated in `[0.0, 1.0]`.
        """
        if not candidates or top_k <= 0:
            return []

        from flashrank import RerankRequest

        ranker = self._get_ranker()
        by_id = {candidate.chunk.chunk_id: candidate for candidate in candidates}
        passages = [
            {"id": candidate.chunk.chunk_id, "text": candidate.chunk.text}
            for candidate in candidates
        ]
        results = ranker.rerank(RerankRequest(query=query, passages=passages))

        reranked: list[RankedCandidate] = []
        for item in results:
            chunk_id = str(item["id"])
            base = by_id.get(chunk_id)
            if base is None:
                continue
            updated = base.model_copy(
                update={"rerank_score": max(0.0, min(1.0, float(item["score"])))}
            )
            reranked.append(updated)

        reranked.sort(key=lambda c: (-(c.rerank_score or 0.0), c.chunk.chunk_id))
        return reranked[:top_k]
