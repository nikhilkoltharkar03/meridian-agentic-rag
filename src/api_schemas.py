"""Pydantic v2 request and response schemas for the FastAPI gateway (`api-spec.md`)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.agents.state import CitationItem
from src.guardrails.schemas import InputGuardrailResult, OutputGuardrailResult
from src.mcp.client import MCPToolDescriptor


class HealthResponse(BaseModel):
    """Operational readiness snapshot returned by `GET /api/v1/health`."""

    status: Literal["healthy", "degraded"] = "healthy"
    version: str
    uptime_seconds: float = Field(..., ge=0.0)
    sandbox_mode: bool = True
    checkpointer_type: str
    services: dict[str, str] = Field(default_factory=dict)


class QueryOptions(BaseModel):
    """Optional runtime controls accepted by query endpoints."""

    max_sub_queries: int = Field(default=3, ge=1, le=5)
    require_citation_verification: bool = True
    confidence_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    bypass_cache: bool = False
    include_adversarial: bool = False
    source_scope: list[str] = Field(default_factory=list)


class QueryRequest(BaseModel):
    """Payload accepted by `POST /api/v1/query` and `POST /api/v1/query/stream`."""

    query: str = Field(..., min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=128)
    sandbox_mode: bool | None = None
    options: QueryOptions = Field(default_factory=QueryOptions)


class GuardrailStatusPayload(BaseModel):
    """Aggregated safety audit returned alongside every query answer."""

    injection_detected: bool = False
    pii_redacted: bool = False
    masked_entities: list[str] = Field(default_factory=list)
    blocked_chunk_ids: list[str] = Field(default_factory=list)
    context_pii_redacted_count: int = 0
    citation_entailment_passed: bool = True
    average_entailment: float = Field(default=1.0, ge=0.0, le=1.0)
    stripped_claims_count: int = 0
    overall_status: Literal["PASSED", "BLOCKED", "PAUSED_APPROVAL", "PARTIAL"] = "PASSED"


class CRAGMetadataPayload(BaseModel):
    """Retrieval, routing, cache, and LLM failover telemetry."""

    route: str = "RAG_SEARCH"
    sub_queries_generated: int = 0
    documents_retrieved: int = 0
    average_relevance_score: float = Field(default=0.0, ge=0.0, le=1.0)
    query_reformulation_triggered: bool = False
    rewrite_attempts: int = 0
    cache_hit: bool = False
    cache_similarity: float | None = None
    llm_tier_used: str = ""
    llm_model_used: str = ""
    llm_fallback_triggered: bool = False
    node_trace: list[str] = Field(default_factory=list)


class QueryResponse(BaseModel):
    """Structured response returned by `POST /api/v1/query`."""

    thread_id: str
    status: Literal["COMPLETED", "PAUSED_WAITING_APPROVAL"] = "COMPLETED"
    answer: str
    citations: list[CitationItem] = Field(default_factory=list)
    guardrail_status: GuardrailStatusPayload
    crag_metadata: CRAGMetadataPayload
    pending_action: dict[str, Any] | None = None
    latency_ms: float = Field(..., ge=0.0)


class ApprovalRequest(BaseModel):
    """Payload accepted by `POST /api/v1/agent/approval` to resume a HITL interrupt."""

    thread_id: str = Field(..., min_length=1, max_length=128)
    decision: Literal["APPROVED", "REJECTED", "MODIFIED"]
    modified_payload: dict[str, Any] | None = None
    reviewer: str = Field(default="admin", min_length=1, max_length=128)


class ApprovalResponse(BaseModel):
    """Confirmation payload returned after resuming a paused LangGraph execution."""

    thread_id: str
    status: Literal["RESUMED", "REJECTED"]
    decision: Literal["APPROVED", "REJECTED", "MODIFIED"]
    action_executed: str | None = None
    result: dict[str, Any] | None = None
    answer: str = ""
    citations: list[CitationItem] = Field(default_factory=list)


class ThreadStateResponse(BaseModel):
    """Inspection payload returned by `GET /api/v1/agent/state/{thread_id}`."""

    thread_id: str
    state_status: Literal["NOT_FOUND", "IDLE", "COMPLETED", "PAUSED_WAITING_APPROVAL"]
    pending_action: dict[str, Any] | None = None
    messages_count: int = 0
    last_answer: str | None = None
    last_checkpoint_timestamp: str | None = None


class GuardrailInspectRequest(BaseModel):
    """Playground request for `POST /api/v1/guardrails/inspect`."""

    text: str = Field(..., min_length=1, max_length=4000)
    candidate_answer: str | None = None
    sources_by_id: dict[str, str] = Field(default_factory=dict)


class GuardrailInspectResponse(BaseModel):
    """Live diagnostic output for the Guardrails inspection UI tab."""

    input_guardrail: InputGuardrailResult
    output_guardrail: OutputGuardrailResult | None = None


class MCPToolsResponse(BaseModel):
    """List of registered MCP v2 tools and their safety annotations."""

    server_name: str
    sandbox_mode: bool
    tools: list[MCPToolDescriptor] = Field(default_factory=list)


class IndexedDocumentSummary(BaseModel):
    """Summary of one logical document indexed in ChromaDB."""

    source_id: str
    source_type: Literal["jira", "gmail", "notion", "upload"]
    title: str
    chunk_count: int = Field(..., ge=1)
    char_count: int = Field(..., ge=0)
    preview: str


class DocumentsListResponse(BaseModel):
    """Response returned by `GET /api/v1/documents`."""

    total_documents: int
    total_chunks: int
    documents: list[IndexedDocumentSummary] = Field(default_factory=list)


class IngestTextRequest(BaseModel):
    """JSON body accepted by `POST /api/v1/documents/ingest-text`."""

    title: str = Field(..., min_length=1, max_length=200)
    text: str = Field(..., min_length=1, max_length=200000)


class IngestDocumentResponse(BaseModel):
    """Confirmation payload returned after indexing a real document."""

    source_id: str
    title: str
    chunks_indexed: int
    total_chunks: int
    filename: str = ""


class RetrievalSearchRequest(BaseModel):
    """Request payload for the live Hybrid RRF Inspector (`POST /api/v1/retrieval/search`)."""

    query: str = Field(..., min_length=1, max_length=2000)
    source_types: list[Literal["jira", "gmail", "notion", "upload"]] = Field(default_factory=list)
    top_k: int = Field(default=5, ge=1, le=20)


class VectorPoint3D(BaseModel):
    """Real 3D PCA-projected embedding coordinate for the Connectors point cloud."""

    id: str
    label: str
    source: Literal["query", "jira", "gmail", "notion", "upload"]
    x: float
    y: float
    z: float
    is_top_match: bool = False


class Vectors3DResponse(BaseModel):
    """Response payload returned by `GET /api/v1/retrieval/vectors`."""

    query: str | None = None
    total_points: int
    top_neighbor_ids: list[str] = Field(default_factory=list)
    points: list[VectorPoint3D] = Field(default_factory=list)
