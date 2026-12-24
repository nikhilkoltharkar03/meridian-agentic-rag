"""Pydantic v2 data contracts for hybrid retrieval, reranking, and semantic caching."""

from pydantic import BaseModel, Field

from src.mcp.schemas import WorkspaceDocumentChunk


class RankedCandidate(BaseModel):
    """A document chunk annotated with per-stage retrieval and reranking scores."""

    chunk: WorkspaceDocumentChunk
    dense_rank: int | None = Field(default=None, ge=1)
    dense_score: float | None = None
    sparse_rank: int | None = Field(default=None, ge=1)
    sparse_score: float | None = None
    rrf_score: float = 0.0
    rerank_score: float | None = None


class RetrievalTimings(BaseModel):
    """Latency breakdown (milliseconds) for each stage of hybrid retrieval."""

    dense_ms: float = 0.0
    sparse_ms: float = 0.0
    fusion_ms: float = 0.0
    rerank_ms: float = 0.0
    total_ms: float = 0.0


class RetrievalResult(BaseModel):
    """Complete output of `HybridRetriever.search()` including CRAG grading metadata."""

    query: str
    candidates: list[RankedCandidate] = Field(default_factory=list)
    dense_top: list[RankedCandidate] = Field(default_factory=list)
    sparse_top: list[RankedCandidate] = Field(default_factory=list)
    total_candidates_fused: int = 0
    average_relevance_score: float = 0.0
    crag_threshold: float = 0.70
    crag_passed: bool = False
    timings: RetrievalTimings = Field(default_factory=RetrievalTimings)


class CachedResponse(BaseModel):
    """A previously verified answer stored in the ChromaDB semantic response cache."""

    cache_key: str
    query: str
    response_json: str
    source_chunk_ids: list[str] = Field(default_factory=list)
    source_scope: list[str] = Field(default_factory=list)
    similarity: float = Field(..., ge=-1.0, le=1.0)
    created_at: str
