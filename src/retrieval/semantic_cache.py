"""ChromaDB + FastEmbed semantic response cache for zero-LLM-call repeat queries."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from src.retrieval.embeddings import EmbeddingService
from src.retrieval.schemas import CachedResponse


def _normalize_scope(source_scope: set[str] | list[str] | None) -> list[str]:
    """Return sorted unique lowercase source scope tags."""
    if not source_scope:
        return []
    return sorted({item.strip().lower() for item in source_scope if item.strip()})


def _scope_key(scope: list[str]) -> str:
    """Serialize normalized source scope into a ChromaDB-filterable string."""
    return ",".join(scope) if scope else "all"


def _make_cache_key(query: str, scope: list[str]) -> str:
    """Build a deterministic SHA-256 cache ID for a normalized query and scope."""
    normalized = " ".join(query.lower().split())
    payload = f"{_scope_key(scope)}::{normalized}".encode()
    return hashlib.sha256(payload).hexdigest()


class SemanticCache:
    """Local persistent semantic response cache backed by ChromaDB cosine similarity.

    Saves free-tier LLM quota by returning previously verified grounded answers
    in <80ms when a new query matches at or above `similarity_threshold` (default
    `0.96`) under the same source scope and backing source chunk IDs.
    """

    def __init__(
        self,
        persist_dir: Path,
        embedder: EmbeddingService,
        *,
        collection_name: str = "semantic_cache",
        similarity_threshold: float = 0.96,
    ) -> None:
        """Initialize the persistent semantic cache collection.

        Args:
            persist_dir: Directory where ChromaDB persists cache SQLite/HNSW state.
            embedder: Dense embedding provider matching query dimensionality.
            collection_name: Dedicated ChromaDB collection name for cached answers.
            similarity_threshold: Minimum cosine similarity in `[0.0, 1.0]` for a hit.

        Raises:
            ValueError: If `similarity_threshold` is outside `[0.0, 1.0]`.
        """
        if not 0.0 <= similarity_threshold <= 1.0:
            raise ValueError(
                f"similarity_threshold must be in [0.0, 1.0], got {similarity_threshold}."
            )
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.similarity_threshold = similarity_threshold
        self._embedder = embedder
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        """Return total number of cached responses currently stored."""
        return int(self._collection.count())

    def store(
        self,
        query: str,
        response_json: str,
        source_chunk_ids: list[str],
        *,
        source_scope: set[str] | list[str] | None = None,
        embedding: list[float] | None = None,
    ) -> str:
        """Upsert a verified response into the semantic cache.

        Args:
            query: Sanitized user query string.
            response_json: JSON-serialized verified response payload.
            source_chunk_ids: Sorted/unique IDs of source chunks supporting the answer.
            source_scope: Optional workspace scope (`jira`, `gmail`, `notion`).
            embedding: Optional precomputed query vector to avoid double embedding.

        Returns:
            Deterministic cache key assigned to the stored record.
        """
        scope = _normalize_scope(source_scope)
        sorted_ids = sorted(set(source_chunk_ids))
        cache_key = _make_cache_key(query, scope)
        vector = embedding if embedding is not None else self._embedder.embed_query(query)
        created_at = datetime.now(UTC).isoformat()

        self._collection.upsert(
            ids=[cache_key],
            documents=[query],
            embeddings=[vector],
            metadatas=[
                {
                    "response_json": response_json,
                    "source_chunk_ids": json.dumps(sorted_ids),
                    "source_scope": json.dumps(scope),
                    "scope_key": _scope_key(scope),
                    "created_at": created_at,
                }
            ],
        )
        return cache_key

    def lookup(
        self,
        query: str,
        *,
        source_scope: set[str] | list[str] | None = None,
        expected_source_chunk_ids: list[str] | None = None,
        bypass_cache: bool = False,
        embedding: list[float] | None = None,
    ) -> CachedResponse | None:
        """Look up a semantically equivalent verified response.

        Args:
            query: Sanitized user query string.
            source_scope: Optional workspace scope; must match the cached entry.
            expected_source_chunk_ids: Optional list of fresh retrieved chunk IDs.
                When supplied, stale cached entries backed by different chunks miss.
            bypass_cache: When `True`, skips cache lookup and returns `None`.
            embedding: Optional precomputed query vector.

        Returns:
            Matching `CachedResponse` on a valid hit, otherwise `None`.
        """
        if bypass_cache or self.count() == 0:
            return None

        scope = _normalize_scope(source_scope)
        skey = _scope_key(scope)
        vector = embedding if embedding is not None else self._embedder.embed_query(query)

        result = self._collection.query(
            query_embeddings=[vector],
            n_results=1,
            where={"scope_key": skey},
            include=["documents", "metadatas", "distances"],
        )

        ids_list = (result.get("ids") or [[]])[0]
        if not ids_list:
            return None

        dist = float((result.get("distances") or [[2.0]])[0][0])
        similarity = max(-1.0, min(1.0, 1.0 - dist))
        if similarity < self.similarity_threshold:
            return None

        meta = (result.get("metadatas") or [[{}]])[0][0] or {}
        stored_chunk_ids: list[str] = json.loads(str(meta.get("source_chunk_ids", "[]")))
        if expected_source_chunk_ids is not None:
            if sorted(set(expected_source_chunk_ids)) != stored_chunk_ids:
                return None

        stored_query = str((result.get("documents") or [[query]])[0][0])
        stored_scope: list[str] = json.loads(str(meta.get("source_scope", "[]")))
        return CachedResponse(
            cache_key=ids_list[0],
            query=stored_query,
            response_json=str(meta.get("response_json", "")),
            source_chunk_ids=stored_chunk_ids,
            source_scope=stored_scope,
            similarity=round(similarity, 6),
            created_at=str(meta.get("created_at", "")),
        )

    def clear(self) -> None:
        """Delete and recreate the semantic cache collection."""
        self._client.delete_collection(name=self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
