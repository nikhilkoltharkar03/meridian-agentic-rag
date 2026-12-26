"""Persistent ChromaDB v1.x vector store wrapper for workspace document chunks."""

import json
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from src.mcp.schemas import WorkspaceDocumentChunk


def _serialize_metadata(chunk: WorkspaceDocumentChunk) -> dict[str, str | int | float | bool]:
    """Flatten chunk metadata to scalar values accepted by ChromaDB v1.x.

    Args:
        chunk: Normalized workspace document chunk.

    Returns:
        Dictionary containing only scalar metadata values.
    """
    meta: dict[str, str | int | float | bool] = {
        "source_type": chunk.source_type,
        "source_id": chunk.source_id,
        "title": chunk.title,
        "url": chunk.url,
    }
    for key, value in chunk.metadata.items():
        if isinstance(value, (str, int, float, bool)):
            meta[key] = value
        else:
            meta[key] = json.dumps(value)
    return meta


def _deserialize_chunk(
    chunk_id: str,
    text: str,
    metadata: dict[str, Any] | None,
) -> WorkspaceDocumentChunk:
    """Reconstruct a `WorkspaceDocumentChunk` from a ChromaDB record.

    Args:
        chunk_id: Stored ChromaDB document ID.
        text: Stored document text content.
        metadata: Stored scalar metadata mapping.

    Returns:
        Reconstructed `WorkspaceDocumentChunk`.
    """
    raw = dict(metadata or {})
    source_type = str(raw.pop("source_type", "notion"))
    source_id = str(raw.pop("source_id", chunk_id))
    title = str(raw.pop("title", source_id))
    url = str(raw.pop("url", ""))
    return WorkspaceDocumentChunk(
        chunk_id=chunk_id,
        source_type=source_type,  # type: ignore[arg-type]
        source_id=source_id,
        title=title,
        text=text,
        url=url,
        metadata=raw,
    )


class ChromaVectorStore:
    """Embedded persistent vector store using `chromadb.PersistentClient`.

    Stores dense embeddings inside `<persist_dir>/chroma.sqlite3` plus HNSW
    binary segments using cosine distance (`hnsw:space = cosine`).
    """

    def __init__(
        self,
        persist_dir: Path,
        collection_name: str = "enterprise_workspace_docs",
    ) -> None:
        """Initialize the persistent ChromaDB client and collection.

        Args:
            persist_dir: Directory where ChromaDB persists SQLite and HNSW data.
            collection_name: Name of the target vector collection.
        """
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self._client = chromadb.PersistentClient(
            path=str(self.persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        """Return total number of vectors stored in the collection."""
        return int(self._collection.count())

    def upsert_documents(
        self,
        chunks: list[WorkspaceDocumentChunk],
        embeddings: list[list[float]],
    ) -> int:
        """Insert or update normalized document chunks with precomputed embeddings.

        Args:
            chunks: Normalized workspace document chunks.
            embeddings: Dense float vectors aligned 1:1 with `chunks`.

        Returns:
            Number of records upserted.

        Raises:
            ValueError: If `len(chunks) != len(embeddings)`.
        """
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"Mismatched chunks ({len(chunks)}) and embeddings ({len(embeddings)})."
            )
        if not chunks:
            return 0

        self._collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            metadatas=[_serialize_metadata(chunk) for chunk in chunks],
            embeddings=embeddings,
        )
        return len(chunks)

    def query_dense(
        self,
        query_embedding: list[float],
        top_k: int = 50,
        source_types: set[str] | None = None,
    ) -> list[tuple[WorkspaceDocumentChunk, float]]:
        """Query top-k nearest chunks by cosine similarity (`1 - cosine_distance`).

        Args:
            query_embedding: Dense float vector for the user query.
            top_k: Maximum number of dense candidates to return.
            source_types: Optional filter limiting results to specific source types.

        Returns:
            List of `(chunk, cosine_similarity)` ordered descending by similarity.
        """
        total = self.count()
        if total == 0 or top_k <= 0:
            return []

        where_filter: dict[str, Any] | None = None
        if source_types:
            ordered_types = sorted(source_types)
            if len(ordered_types) == 1:
                where_filter = {"source_type": ordered_types[0]}
            else:
                where_filter = {"source_type": {"$in": ordered_types}}

        result = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, total),
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        ids_list = (result.get("ids") or [[]])[0]
        docs_list = (result.get("documents") or [[]])[0]
        metas_list = (result.get("metadatas") or [[]])[0]
        dists_list = (result.get("distances") or [[]])[0]

        matches: list[tuple[WorkspaceDocumentChunk, float]] = []
        for chunk_id, text, meta, dist in zip(
            ids_list, docs_list, metas_list, dists_list, strict=True
        ):
            similarity = max(-1.0, min(1.0, 1.0 - float(dist)))
            chunk = _deserialize_chunk(chunk_id, text or "", meta)
            matches.append((chunk, similarity))

        matches.sort(key=lambda item: (-item[1], item[0].chunk_id))
        return matches

    def get_all_documents(self) -> list[WorkspaceDocumentChunk]:
        """Retrieve all stored chunks for building the in-memory BM25 sparse index.

        Returns:
            List of all `WorkspaceDocumentChunk` records in the collection.
        """
        if self.count() == 0:
            return []

        result = self._collection.get(include=["documents", "metadatas"])
        ids_list = result.get("ids") or []
        docs_list = result.get("documents") or []
        metas_list = result.get("metadatas") or []

        chunks = [
            _deserialize_chunk(chunk_id, text or "", meta)
            for chunk_id, text, meta in zip(ids_list, docs_list, metas_list, strict=True)
        ]
        chunks.sort(key=lambda c: c.chunk_id)
        return chunks

    def get_all_with_embeddings(
        self,
    ) -> tuple[list[WorkspaceDocumentChunk], list[list[float]]]:
        """Retrieve all stored chunks together with their dense embedding vectors.

        Returns:
            Tuple `(chunks, embeddings)` sorted deterministically by `chunk_id`.
        """
        if self.count() == 0:
            return [], []

        result = self._collection.get(include=["documents", "metadatas", "embeddings"])
        ids_list = result.get("ids") or []
        docs_list = result.get("documents") or []
        metas_list = result.get("metadatas") or []
        embs_raw = result.get("embeddings")
        embs_list = list(embs_raw) if embs_raw is not None else []

        paired = [
            (
                _deserialize_chunk(chunk_id, text or "", meta),
                [float(v) for v in emb],
            )
            for chunk_id, text, meta, emb in zip(
                ids_list, docs_list, metas_list, embs_list, strict=True
            )
        ]
        paired.sort(key=lambda item: item[0].chunk_id)
        return [item[0] for item in paired], [item[1] for item in paired]

    def delete_by_ids(self, chunk_ids: list[str]) -> int:
        """Delete document chunks matching `chunk_ids` from the collection.

        Args:
            chunk_ids: List of ChromaDB chunk IDs to remove.

        Returns:
            Number of IDs requested for deletion.
        """
        if not chunk_ids:
            return 0
        self._collection.delete(ids=chunk_ids)
        return len(chunk_ids)

    def reset(self) -> None:
        """Delete and recreate the collection cleanly."""
        self._client.delete_collection(name=self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
