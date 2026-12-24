"""Sparse BM25 indexing, Reciprocal Rank Fusion (RRF), and CRAG relevance scoring."""

import re

from rank_bm25 import BM25Okapi

from src.mcp.schemas import WorkspaceDocumentChunk
from src.retrieval.schemas import RankedCandidate

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokenize_for_bm25(text: str) -> list[str]:
    """Lowercase and tokenize text while keeping hyphenated IDs intact.

    Preserving hyphenated tokens ensures exact ticket and document identifiers
    such as `JIRA-1042`, `GMAIL-892`, and `NOTION-08` match with high IDF weight.

    Args:
        text: Input document or query text.

    Returns:
        Ordered list of normalized alphanumeric/hyphenated tokens.
    """
    return _TOKEN_PATTERN.findall(text.lower())


class BM25Index:
    """In-memory sparse keyword index backed by `rank_bm25.BM25Okapi`."""

    def __init__(self, chunks: list[WorkspaceDocumentChunk]) -> None:
        """Build a BM25 index over normalized workspace document chunks.

        Args:
            chunks: Workspace document chunks to tokenize and index.
        """
        self._chunks = list(chunks)
        self._tokenized_corpus = [tokenize_for_bm25(chunk.text) for chunk in self._chunks]
        self._bm25: BM25Okapi | None = (
            BM25Okapi(self._tokenized_corpus) if self._tokenized_corpus else None
        )

    def __len__(self) -> int:
        """Return number of indexed document chunks."""
        return len(self._chunks)

    def search(
        self,
        query: str,
        top_k: int = 50,
        source_types: set[str] | None = None,
    ) -> list[tuple[WorkspaceDocumentChunk, float]]:
        """Score indexed chunks with BM25 and return positive-scoring matches.

        Args:
            query: User search query.
            top_k: Maximum number of matching chunks to return.
            source_types: Optional filter limiting results to specific source types
                (e.g., `{"jira", "gmail"}`).

        Returns:
            List of `(chunk, bm25_score)` tuples ordered by descending score.
        """
        if not self._bm25 or top_k <= 0:
            return []

        tokens = tokenize_for_bm25(query)
        if not tokens:
            return []

        scores = self._bm25.get_scores(tokens)
        matches: list[tuple[WorkspaceDocumentChunk, float]] = []
        for chunk, raw_score in zip(self._chunks, scores, strict=True):
            score = float(raw_score)
            if score <= 0.0:
                continue
            if source_types and chunk.source_type not in source_types:
                continue
            matches.append((chunk, score))

        matches.sort(key=lambda item: (-item[1], item[0].chunk_id))
        return matches[:top_k]


def reciprocal_rank_fusion(
    dense_results: list[tuple[WorkspaceDocumentChunk, float]],
    sparse_results: list[tuple[WorkspaceDocumentChunk, float]],
    k: int = 60,
    top_k: int = 50,
) -> list[RankedCandidate]:
    """Blend dense and sparse ranked lists via Reciprocal Rank Fusion (RRF).

    Uses the standard smoothing formula:
        `score(d) = 1 / (k + rank_dense(d)) + 1 / (k + rank_sparse(d))`
    where ranks are 1-indexed. Missing lists contribute 0 to a document's score.

    Args:
        dense_results: `(chunk, cosine_similarity)` ordered from best to worst.
        sparse_results: `(chunk, bm25_score)` ordered from best to worst.
        k: Smoothing constant preventing top-rank domination (default: `60`).
        top_k: Maximum number of fused candidates to return.

    Returns:
        Fused `RankedCandidate` list sorted deterministically by descending RRF score.

    Raises:
        ValueError: If `k < 1` or `top_k < 0`.
    """
    if k < 1:
        raise ValueError(f"RRF smoothing constant k must be >= 1, got {k}.")
    if top_k < 0:
        raise ValueError(f"top_k must be >= 0, got {top_k}.")
    if top_k == 0:
        return []

    fused: dict[str, RankedCandidate] = {}

    for rank, (chunk, score) in enumerate(dense_results, start=1):
        entry = fused.get(chunk.chunk_id)
        if entry is None:
            entry = RankedCandidate(chunk=chunk)
            fused[chunk.chunk_id] = entry
        entry.dense_rank = rank
        entry.dense_score = float(score)
        entry.rrf_score += 1.0 / (k + rank)

    for rank, (chunk, score) in enumerate(sparse_results, start=1):
        entry = fused.get(chunk.chunk_id)
        if entry is None:
            entry = RankedCandidate(chunk=chunk)
            fused[chunk.chunk_id] = entry
        entry.sparse_rank = rank
        entry.sparse_score = float(score)
        entry.rrf_score += 1.0 / (k + rank)

    ordered = sorted(
        fused.values(),
        key=lambda c: (
            -c.rrf_score,
            -(c.dense_score if c.dense_score is not None else -1.0),
            c.chunk.chunk_id,
        ),
    )
    return ordered[:top_k]


def compute_crag_relevance(candidates: list[RankedCandidate], top_n: int = 3) -> float:
    """Compute a normalized average relevance score for CRAG gating (0 LLM calls).

    Prefers the calibrated `rerank_score` from FlashRank when available, falling
    back to clamped `dense_score` (`[0.0, 1.0]`).

    Args:
        candidates: Ranked candidates returned by retrieval/reranking.
        top_n: Number of top candidates to average over.

    Returns:
        Mean relevance score in `[0.0, 1.0]`, or `0.0` if `candidates` is empty.
    """
    if not candidates or top_n <= 0:
        return 0.0

    slice_items = candidates[:top_n]
    scores: list[float] = []
    for candidate in slice_items:
        if candidate.rerank_score is not None:
            scores.append(max(0.0, min(1.0, float(candidate.rerank_score))))
        elif candidate.dense_score is not None:
            scores.append(max(0.0, min(1.0, float(candidate.dense_score))))
        else:
            scores.append(0.0)

    return sum(scores) / len(scores)
