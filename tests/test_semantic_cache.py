"""Unit tests for `SemanticCache` similarity hits, scope isolation, and staleness checks."""

import json
import math
from pathlib import Path

import pytest

from src.retrieval.semantic_cache import SemanticCache


class _DeterministicEmbedder:
    """Simple normalized 3-D embedder separating Apollo, Budget, and Paraphrases."""

    def _encode(self, text: str) -> list[float]:
        lowered = text.lower()
        if "budget" in lowered or "finops" in lowered:
            raw = (0.05, 1.0, 0.05)
        elif "apollo" in lowered and "blocker" in lowered:
            raw = (1.0, 0.05, 0.05)
        elif "apollo" in lowered and "delay" in lowered:
            # Very close semantic paraphrase (~0.999 cosine similarity)
            raw = (0.99, 0.07, 0.05)
        else:
            raw = (0.05, 0.05, 1.0)
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._encode(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._encode(text)


def test_semantic_cache_hit_miss_and_bypass(tmp_path: Path) -> None:
    """Return cached payload for near-identical paraphrases and respect threshold/bypass."""
    cache = SemanticCache(
        persist_dir=tmp_path / "cache",
        embedder=_DeterministicEmbedder(),
        similarity_threshold=0.96,
    )
    payload = json.dumps({"summary": "Apollo blocked by JIRA-1042"})
    cache.store(
        query="What are the blockers for Project Apollo?",
        response_json=payload,
        source_chunk_ids=["jira:JIRA-1042", "gmail:GMAIL-892"],
    )
    assert cache.count() == 1

    # Paraphrase hits cleanly
    hit = cache.lookup("Why is Project Apollo delayed?")
    assert hit is not None
    assert hit.similarity >= 0.96
    assert hit.response_json == payload
    assert hit.source_chunk_ids == ["gmail:GMAIL-892", "jira:JIRA-1042"]

    # Unrelated query misses
    assert cache.lookup("What is the Q4 cloud budget cap?") is None

    # Explicit bypass skips hit
    assert cache.lookup("What are the blockers for Project Apollo?", bypass_cache=True) is None


def test_semantic_cache_invalidates_on_stale_chunks_and_isolates_scope(tmp_path: Path) -> None:
    """Miss when backing source IDs change or query scope differs."""
    cache = SemanticCache(
        persist_dir=tmp_path / "cache",
        embedder=_DeterministicEmbedder(),
        similarity_threshold=0.96,
    )
    cache.store(
        query="What are the blockers for Project Apollo?",
        response_json='{"summary": "scoped"}',
        source_chunk_ids=["jira:JIRA-1042"],
        source_scope={"jira"},
    )

    # Matching scope & matching chunk IDs -> hit
    hit = cache.lookup(
        "Why is Project Apollo delayed?",
        source_scope={"jira"},
        expected_source_chunk_ids=["jira:JIRA-1042"],
    )
    assert hit is not None

    # Different scope -> miss
    assert cache.lookup("Why is Project Apollo delayed?", source_scope={"gmail"}) is None
    assert cache.lookup("Why is Project Apollo delayed?") is None

    # Changed backing chunk IDs -> stale miss
    assert (
        cache.lookup(
            "Why is Project Apollo delayed?",
            source_scope={"jira"},
            expected_source_chunk_ids=["jira:JIRA-1042", "jira:JIRA-1048"],
        )
        is None
    )

    cache.clear()
    assert cache.count() == 0


def test_semantic_cache_validates_threshold(tmp_path: Path) -> None:
    """Reject out-of-range similarity thresholds."""
    with pytest.raises(ValueError, match="similarity_threshold"):
        SemanticCache(
            persist_dir=tmp_path / "cache",
            embedder=_DeterministicEmbedder(),
            similarity_threshold=1.5,
        )
