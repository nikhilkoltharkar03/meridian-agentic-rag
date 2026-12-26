"""Unit and API tests for real document extraction, chunking, ingestion, and deletion."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from src.agents import FourTierLLMRouter, build_default_dependencies
from src.config import Settings
from src.main import create_app
from src.retrieval import (
    ChromaVectorStore,
    HybridRetriever,
    SemanticCache,
    chunk_text,
    extract_text_from_upload,
    ingest_document,
)


class _HashEmbedder:
    def embed_query(self, text: str) -> list[float]:
        lowered = text.lower()
        return [
            1.0 if "resume" in lowered or "python" in lowered else 0.1,
            1.0 if "fastapi" in lowered or "rag" in lowered else 0.1,
            0.5,
        ]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


def test_chunk_text_word_boundaries_and_overlap() -> None:
    """Chunker splits long text cleanly at word boundaries without empty pieces."""
    text = " ".join(f"word{i}" for i in range(250))
    chunks = chunk_text(text, chunk_size=300, overlap=60)
    assert len(chunks) >= 4
    assert all(len(c) <= 300 for c in chunks)
    assert chunks[0].startswith("word0")
    assert chunks[-1].endswith("word249")


def test_extract_text_rejects_unsupported_or_empty_files() -> None:
    """Upload extractor validates extensions and non-empty payloads."""
    assert (
        extract_text_from_upload("notes.md", b"# Heading\nHello world") == "# Heading\nHello world"
    )
    with pytest.raises(ValueError, match="Unsupported file type"):
        extract_text_from_upload("malware.exe", b"MZ...")
    with pytest.raises(ValueError, match="No readable text"):
        extract_text_from_upload("empty.txt", b"   ")


def test_ingest_list_and_delete_documents_api(tmp_path: Path) -> None:
    """Full lifecycle: paste/upload -> embed in ChromaDB -> list -> query -> delete."""
    settings = Settings(
        app_env="test",
        mcp_sandbox_mode=True,
        chroma_persist_dir=tmp_path / "chroma",
        checkpointer_type="memory",
    )
    embedder = _HashEmbedder()
    store = ChromaVectorStore(persist_dir=tmp_path / "chroma", collection_name="upload_test")
    retriever = HybridRetriever(vector_store=store, embedder=embedder)
    cache = SemanticCache(persist_dir=tmp_path / "cache", embedder=embedder)
    deps = build_default_dependencies(
        settings=settings,
        llm_router=FourTierLLMRouter(settings=settings, synthesis_providers=[], fast_providers=[]),
        retriever=retriever,
        semantic_cache=cache,
        auto_wire_retrieval=False,
    )
    app = create_app(settings=settings, deps=deps, checkpointer=InMemorySaver())

    with TestClient(app) as client:
        # Paste text doc -> DOC-101
        res_text = client.post(
            "/api/v1/documents/ingest-text",
            json={
                "title": "Nikhil Placement Notes",
                "text": "Built Meridian Agentic RAG with FastAPI, LangGraph, and ChromaDB.",
            },
        )
        assert res_text.status_code == 200
        assert res_text.json()["source_id"] == "DOC-101"

        # Upload markdown file -> DOC-102
        res_file = client.post(
            "/api/v1/documents/ingest",
            files={
                "file": ("resume_summary.md", b"Python FastAPI developer building RAG systems.")
            },
        )
        assert res_file.status_code == 200
        assert res_file.json()["source_id"] == "DOC-102"

        # List shows both uploaded documents first
        listed = client.get("/api/v1/documents").json()
        assert listed["total_documents"] == 2
        ids = [d["source_id"] for d in listed["documents"]]
        assert "DOC-101" in ids and "DOC-102" in ids

        # Delete DOC-101 cleanly
        deleted = client.delete("/api/v1/documents/DOC-101")
        assert deleted.status_code == 200
        assert deleted.json()["chunks_removed"] == 1
        assert client.get("/api/v1/documents").json()["total_documents"] == 1

        # Missing delete returns 404
        assert client.delete("/api/v1/documents/DOC-999").status_code == 404


def test_ingest_document_assigns_monotonic_ids_and_clears_cache(tmp_path: Path) -> None:
    """Direct ingestion increments DOC IDs and clears stale SemanticCache entries."""
    embedder = _HashEmbedder()
    store = ChromaVectorStore(persist_dir=tmp_path / "chroma", collection_name="mono_test")
    retriever = HybridRetriever(vector_store=store, embedder=embedder)
    cache = SemanticCache(persist_dir=tmp_path / "cache", embedder=embedder)
    cache.store("old query", '{"answer":"old"}', ["DOC-101"])
    assert cache.count() == 1

    id1, _ = ingest_document(
        retriever, title="First", text="Alpha beta gamma", semantic_cache=cache
    )
    id2, _ = ingest_document(
        retriever, title="Second", text="Delta epsilon zeta", semantic_cache=cache
    )
    assert (id1, id2) == ("DOC-101", "DOC-102")
    assert cache.count() == 0
