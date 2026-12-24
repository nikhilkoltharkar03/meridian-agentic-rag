"""Integration tests for `ChromaVectorStore` and `HybridRetriever` using fake encoders."""

import math
from pathlib import Path

import pytest

from src.mcp.schemas import WorkspaceDocumentChunk, load_all_sandbox_documents
from src.retrieval.hybrid import HybridRetriever
from src.retrieval.schemas import RankedCandidate
from src.retrieval.vector_store import ChromaVectorStore

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "data" / "mock_fixtures"


class _FakeEmbedder:
    """Deterministic 4-D topic embedder requiring zero model downloads."""

    _TOPICS = (
        ("postgres", "lock", "users", "migration", "jira-1042", "dba", "16:00"),
        ("redis", "cache", "memory", "oom", "jira-1048"),
        ("budget", "finops", "cap", "18500", "notion-08"),
        ("guardrail", "presidio", "pii", "nli", "hitl", "injection"),
    )

    def _encode(self, text: str) -> list[float]:
        lowered = text.lower()
        vec = [
            float(sum(1 for keyword in group if keyword in lowered)) + 0.01
            for group in self._TOPICS
        ]
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._encode(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._encode(text)


class _FakeReranker:
    """Deterministic reranker scoring overlap between query terms and chunk text."""

    def rerank(
        self,
        query: str,
        candidates: list[RankedCandidate],
        top_k: int,
    ) -> list[RankedCandidate]:
        q_terms = set(query.lower().split())
        scored: list[RankedCandidate] = []
        for candidate in candidates:
            body = candidate.chunk.text.lower()
            overlap = sum(1 for term in q_terms if term in body)
            score = min(1.0, overlap / max(1, len(q_terms)))
            scored.append(candidate.model_copy(update={"rerank_score": score}))
        scored.sort(key=lambda c: (-(c.rerank_score or 0.0), c.chunk.chunk_id))
        return scored[:top_k]


def _build_seeded_store(tmp_path: Path) -> tuple[ChromaVectorStore, list[WorkspaceDocumentChunk]]:
    chunks = load_all_sandbox_documents(FIXTURES_DIR)
    embedder = _FakeEmbedder()
    store = ChromaVectorStore(persist_dir=tmp_path / "chroma", collection_name="test_docs")
    store.upsert_documents(chunks, embedder.embed_documents([c.text for c in chunks]))
    return store, chunks


def test_chroma_store_upsert_query_and_reset(tmp_path: Path) -> None:
    """Verify idempotent upsert, dense filtering, full fetch, and collection reset."""
    store, chunks = _build_seeded_store(tmp_path)
    assert store.count() == len(chunks) == 15

    # Re-upserting same IDs is idempotent
    embedder = _FakeEmbedder()
    store.upsert_documents(chunks[:2], embedder.embed_documents([c.text for c in chunks[:2]]))
    assert store.count() == 15

    jira_only = store.query_dense(
        embedder.embed_query("postgres lock migration"),
        top_k=5,
        source_types={"jira"},
    )
    assert jira_only
    assert all(chunk.source_type == "jira" for chunk, _ in jira_only)

    all_docs = store.get_all_documents()
    assert len(all_docs) == 15

    store.reset()
    assert store.count() == 0


def test_chroma_store_rejects_mismatched_embeddings(tmp_path: Path) -> None:
    """Raise `ValueError` if chunk and embedding counts differ."""
    store = ChromaVectorStore(persist_dir=tmp_path / "chroma", collection_name="mismatch")
    chunks = load_all_sandbox_documents(FIXTURES_DIR)[:2]
    with pytest.raises(ValueError, match="Mismatched chunks"):
        store.upsert_documents(chunks, [[0.1, 0.2]])


def test_hybrid_retriever_ranks_apollo_lock_and_grades_crag(tmp_path: Path) -> None:
    """End-to-end hybrid retrieval ranks JIRA-1042 top and passes CRAG threshold."""
    store, _ = _build_seeded_store(tmp_path)
    retriever = HybridRetriever(
        vector_store=store,
        embedder=_FakeEmbedder(),
        reranker=_FakeReranker(),
        rrf_k=60,
        top_k_candidates=10,
        top_k_final=3,
        crag_threshold=0.70,
    )

    result = retriever.search("postgres lock migration users JIRA-1042")
    assert len(result.candidates) == 3
    assert result.candidates[0].chunk.source_id == "JIRA-1042"
    assert result.candidates[0].rerank_score is not None
    assert result.crag_passed is True
    assert result.dense_top
    assert result.sparse_top
    assert result.timings.total_ms >= 0.0

    # Source scoping restricts output to Notion pages only
    notion_result = retriever.search(
        "budget cap finops 18500",
        source_types={"notion"},
        top_k=2,
    )
    assert all(c.chunk.source_type == "notion" for c in notion_result.candidates)
    assert notion_result.candidates[0].chunk.source_id == "NOTION-08"

    # Low-relevance query fails CRAG gate cleanly (triggers rewrite downstream)
    weak = retriever.search("quantum entanglement telescope mars")
    assert weak.crag_passed is False
