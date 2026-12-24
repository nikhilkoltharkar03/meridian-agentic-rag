"""Unit tests for BM25 tokenization, Reciprocal Rank Fusion, and CRAG scoring."""

import pytest

from src.mcp.schemas import WorkspaceDocumentChunk
from src.retrieval.fusion import (
    BM25Index,
    compute_crag_relevance,
    reciprocal_rank_fusion,
    tokenize_for_bm25,
)
from src.retrieval.schemas import RankedCandidate


def _make_chunk(
    chunk_id: str,
    source_type: str,
    source_id: str,
    title: str,
    text: str,
) -> WorkspaceDocumentChunk:
    return WorkspaceDocumentChunk(
        chunk_id=chunk_id,
        source_type=source_type,  # type: ignore[arg-type]
        source_id=source_id,
        title=title,
        text=text,
        url=f"https://example.internal/{source_id}",
    )


def test_tokenize_preserves_hyphenated_identifiers() -> None:
    """Keep exact ticket/document IDs like JIRA-1042 and GMAIL-892 intact."""
    tokens = tokenize_for_bm25("Check JIRA-1042 & GMAIL-892 for users_table v2 lock!")
    assert "jira-1042" in tokens
    assert "gmail-892" in tokens
    assert "users" in tokens
    assert "table" in tokens
    assert "lock" in tokens


def test_bm25_index_matches_exact_ticket_id_and_filters_sources() -> None:
    """Rank exact ticket identifier first and respect `source_types` filtering."""
    chunks = [
        _make_chunk("jira:JIRA-1042", "jira", "JIRA-1042", "Lock timeout", "JIRA-1042 users lock"),
        _make_chunk("gmail:GMAIL-892", "gmail", "GMAIL-892", "DBA sync", "Patch for users lock"),
        _make_chunk("notion:NOTION-08", "notion", "NOTION-08", "FinOps", "Monthly cloud cap 18500"),
    ]
    index = BM25Index(chunks)

    results = index.search("JIRA-1042 lock", top_k=5)
    assert len(results) == 2
    assert results[0][0].source_id == "JIRA-1042"
    assert results[0][1] > results[1][1]

    gmail_only = index.search("users lock", top_k=5, source_types={"gmail"})
    assert [chunk.source_id for chunk, _ in gmail_only] == ["GMAIL-892"]

    empty = index.search("completely unrelated quantum", top_k=5)
    assert empty == []


def test_bm25_handles_empty_corpus() -> None:
    """Return empty matches safely when constructed with no chunks."""
    index = BM25Index([])
    assert len(index) == 0
    assert index.search("anything", top_k=5) == []


def test_reciprocal_rank_fusion_exact_math_and_ordering() -> None:
    """Verify exact RRF formula `1/(k+r_dense) + 1/(k+r_sparse)` with k=60."""
    doc_a = _make_chunk("jira:A", "jira", "A", "A", "doc a")
    doc_b = _make_chunk("gmail:B", "gmail", "B", "B", "doc b")
    doc_c = _make_chunk("notion:C", "notion", "C", "C", "doc c")

    dense = [(doc_a, 0.90), (doc_c, 0.80)]
    sparse = [(doc_b, 12.0), (doc_a, 9.0)]

    fused = reciprocal_rank_fusion(dense, sparse, k=60, top_k=10)
    assert [c.chunk.source_id for c in fused] == ["A", "B", "C"]

    expected_a = (1.0 / 61.0) + (1.0 / 62.0)
    expected_b = 1.0 / 61.0
    expected_c = 1.0 / 62.0
    assert fused[0].rrf_score == pytest.approx(expected_a)
    assert fused[0].dense_rank == 1
    assert fused[0].sparse_rank == 2
    assert fused[1].rrf_score == pytest.approx(expected_b)
    assert fused[1].dense_rank is None
    assert fused[2].rrf_score == pytest.approx(expected_c)
    assert fused[2].sparse_rank is None


def test_reciprocal_rank_fusion_validates_arguments() -> None:
    """Reject invalid smoothing constant or negative top_k."""
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], [], k=0, top_k=5)
    with pytest.raises(ValueError):
        reciprocal_rank_fusion([], [], k=60, top_k=-1)
    assert reciprocal_rank_fusion([], [], k=60, top_k=0) == []


def test_compute_crag_relevance_prefers_rerank_score() -> None:
    """Average `rerank_score` over top-N when present, else clamped `dense_score`."""
    c1 = RankedCandidate(
        chunk=_make_chunk("jira:1", "jira", "1", "t1", "x"),
        dense_score=0.40,
        rerank_score=0.95,
    )
    c2 = RankedCandidate(
        chunk=_make_chunk("jira:2", "jira", "2", "t2", "y"),
        dense_score=0.50,
        rerank_score=0.85,
    )
    c3 = RankedCandidate(
        chunk=_make_chunk("jira:3", "jira", "3", "t3", "z"),
        dense_score=1.2,
    )
    assert compute_crag_relevance([c1, c2, c3], top_n=2) == pytest.approx(0.90)
    assert compute_crag_relevance([c3], top_n=3) == pytest.approx(1.0)
    assert compute_crag_relevance([], top_n=3) == 0.0
