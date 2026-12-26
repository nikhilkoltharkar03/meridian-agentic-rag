"""Unit and API tests for 3D PCA projection, live RRF search, and vector cloud endpoints."""

from pathlib import Path

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from src.agents import FourTierLLMRouter, build_default_dependencies
from src.config import Settings
from src.main import create_app
from src.mcp import load_all_sandbox_documents
from src.retrieval import ChromaVectorStore, HybridRetriever, project_embeddings_3d

FIXTURES_DIR = Path("data/mock_fixtures")


class _ToyEmbedder:
    def embed_query(self, text: str) -> list[float]:
        lowered = text.lower()
        return [
            1.0 if ("lock" in lowered or "postgres" in lowered or "jira" in lowered) else 0.1,
            1.0 if ("budget" in lowered or "cap" in lowered or "notion" in lowered) else 0.1,
            1.0 if ("dba" in lowered or "email" in lowered or "gmail" in lowered) else 0.1,
            0.3,
        ]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]


def test_project_embeddings_3d_handles_edge_cases_and_bounds() -> None:
    """PCA projector handles 0, 1, 2, and many vectors inside [-1, 1]."""
    assert project_embeddings_3d([]) == []
    assert project_embeddings_3d([[1.0, 2.0, 3.0]]) == [(0.0, 0.0, 0.0)]
    two = project_embeddings_3d([[1.0, 0.0, 0.0], [-1.0, 0.0, 0.0]])
    assert len(two) == 2
    many = project_embeddings_3d(
        [[1.0, 0.0, 0.0, 0.0], [0.0, 2.0, 0.0, 0.0], [0.0, 0.0, 3.0, 0.0], [0.5, 0.5, 0.5, 1.0]]
    )
    assert len(many) == 4
    for x, y, z in many:
        assert -1.0 <= x <= 1.0 and -1.0 <= y <= 1.0 and -1.0 <= z <= 1.0


def test_retrieval_search_and_vectors_endpoints(tmp_path: Path) -> None:
    """Verify `/retrieval/search` returns real RRF data and `/retrieval/vectors` returns 3D PCA."""
    settings = Settings(
        app_env="test",
        mcp_sandbox_mode=True,
        mcp_fixtures_dir=FIXTURES_DIR,
        checkpointer_type="memory",
    )
    embedder = _ToyEmbedder()
    store = ChromaVectorStore(persist_dir=tmp_path / "chroma", collection_name="vec_test")
    docs = load_all_sandbox_documents(FIXTURES_DIR)[:6]
    store.upsert_documents(docs, embedder.embed_documents([d.text for d in docs]))
    retriever = HybridRetriever(vector_store=store, embedder=embedder)
    deps = build_default_dependencies(
        settings=settings,
        llm_router=FourTierLLMRouter(settings=settings, synthesis_providers=[], fast_providers=[]),
        retriever=retriever,
        auto_wire_retrieval=False,
    )
    app = create_app(settings=settings, deps=deps, checkpointer=InMemorySaver())

    with TestClient(app) as client:
        search_res = client.post(
            "/api/v1/retrieval/search",
            json={"query": "Postgres lock timeout JIRA-1042", "top_k": 3},
        )
        assert search_res.status_code == 200
        body = search_res.json()
        assert len(body["candidates"]) == 3
        assert body["timings"]["total_ms"] >= 0.0
        assert len(body["dense_top"]) > 0
        assert len(body["sparse_top"]) > 0

        vec_res = client.get("/api/v1/retrieval/vectors", params={"query": "Postgres lock"})
        assert vec_res.status_code == 200
        vbody = vec_res.json()
        assert vbody["total_points"] == 7  # 6 docs + 1 live query vector
        assert any(p["id"] == "QUERY" and p["source"] == "query" for p in vbody["points"])
        assert len(vbody["top_neighbor_ids"]) > 0
