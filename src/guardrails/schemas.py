"""Pydantic v2 data models for input, execution (HITL), and output guardrails."""

from typing import Any, Literal

from pydantic import BaseModel, Field

from src.mcp.schemas import WorkspaceDocumentChunk


class RedactedEntity(BaseModel):
    """Metadata describing a single PII entity masked in input or context text."""

    entity_type: str
    original_value: str
    placeholder: str
    start: int = Field(..., ge=0)
    end: int = Field(..., ge=0)


class PIIRedactionResult(BaseModel):
    """Output of `PIIRedactor.redact()` containing masked text and audit entries."""

    sanitized_text: str
    pii_detected: bool = False
    entities: list[RedactedEntity] = Field(default_factory=list)
    masked_summary: list[str] = Field(default_factory=list)
    engine_used: str = "regex"
    latency_ms: float = 0.0


class InjectionScanResult(BaseModel):
    """Output of direct or indirect prompt injection scanning."""

    is_malicious: bool = False
    score: float = Field(default=0.0, ge=0.0, le=1.0)
    threshold: float = Field(default=0.80, ge=0.0, le=1.0)
    categories: list[str] = Field(default_factory=list)
    matched_patterns: list[str] = Field(default_factory=list)
    scanner_used: str = "pattern"
    latency_ms: float = 0.0


class InputGuardrailResult(BaseModel):
    """Combined Layer 1 verdict for an incoming user prompt."""

    allowed: bool = True
    sanitized_query: str
    pii: PIIRedactionResult
    injection: InjectionScanResult
    refusal_response: str | None = None
    total_latency_ms: float = 0.0


class ContextSanitizationResult(BaseModel):
    """Result of scanning and redacting retrieved MCP/RAG document chunks."""

    clean_chunks: list[WorkspaceDocumentChunk] = Field(default_factory=list)
    blocked_chunk_ids: list[str] = Field(default_factory=list)
    pii_redacted_count: int = 0
    injection_findings: dict[str, list[str]] = Field(default_factory=dict)


class NLIScore(BaseModel):
    """Natural Language Inference probability distribution for premise vs hypothesis."""

    entailment: float = Field(..., ge=0.0, le=1.0)
    neutral: float = Field(..., ge=0.0, le=1.0)
    contradiction: float = Field(..., ge=0.0, le=1.0)


class ClaimVerification(BaseModel):
    """Verification outcome for a single synthesized sentence against cited sources."""

    sentence: str
    citations: list[str] = Field(default_factory=list)
    status: Literal["PASSED", "STRIPPED", "UNCITED"]
    best_source_id: str | None = None
    entailment_score: float = Field(default=0.0, ge=0.0, le=1.0)
    contradiction_score: float = Field(default=0.0, ge=0.0, le=1.0)
    reason: str = ""


class OutputGuardrailResult(BaseModel):
    """Combined Layer 3 verification report for a generated assistant response."""

    passed: bool
    verified_text: str
    average_entailment: float = Field(default=0.0, ge=0.0, le=1.0)
    threshold: float = Field(default=0.95, ge=0.0, le=1.0)
    claims: list[ClaimVerification] = Field(default_factory=list)
    stripped_count: int = 0
    latency_ms: float = 0.0


class HITLActionRequest(BaseModel):
    """Payload surfaced to the UI when LangGraph triggers `interrupt()` on a write tool."""

    tool_name: str
    target_id: str
    before_state: dict[str, Any] = Field(default_factory=dict)
    proposed_state: dict[str, Any] = Field(default_factory=dict)
    reason: str


class HITLDecision(BaseModel):
    """Supervisor decision payload passed to `Command(resume=...)`."""

    decision: Literal["APPROVED", "REJECTED", "MODIFIED"]
    modified_payload: dict[str, Any] | None = None
    reviewer: str = "admin"
