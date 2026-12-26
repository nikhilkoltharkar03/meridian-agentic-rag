"""Typed state definitions and output contracts for the LangGraph orchestration DAG."""

from __future__ import annotations

from typing import Annotated, Any, Literal, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field

from src.mcp.schemas import WorkspaceDocumentChunk

RouteDecision = Literal["DIRECT", "RAG_SEARCH", "MULTI_HOP_MCP"]


class ProposedAction(BaseModel):
    """Structured description of a mutating MCP tool action gated by HITL approval."""

    tool_name: str
    target_id: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""


class CitationItem(BaseModel):
    """Verified source citation attached to the synthesized assistant response."""

    source_type: Literal["jira", "gmail", "notion", "upload"]
    source_id: str
    title: str
    snippet: str
    entailment_score: float = Field(default=0.0, ge=0.0, le=1.0)
    url: str = ""


class AgentState(TypedDict, total=False):
    """Immutable LangGraph state dictionary passed between DAG execution nodes.

    Follows `rules.md` Rule 4.1 & 4.2: nodes return partial update dictionaries
    and never mutate `state` in place; `messages` uses `add_messages` reducer.
    """

    # Conversation stream (append-only via reducer)
    messages: Annotated[list[AnyMessage], add_messages]

    # Request metadata & input guardrails
    raw_query: str
    sanitized_query: str
    source_scope: list[str]
    bypass_cache: bool
    include_adversarial: bool
    guardrail_allowed: bool
    refusal_response: str | None
    pii_redacted: bool
    masked_entities: list[str]
    injection_detected: bool

    # Semantic cache
    cache_hit: bool
    cache_similarity: float | None

    # Adaptive router & query rewriting
    route: RouteDecision
    route_reason: str
    sub_queries: list[str]
    active_query: str
    rewrite_attempts: int

    # Retrieval & CRAG
    retrieved_chunks: list[WorkspaceDocumentChunk]
    blocked_chunk_ids: list[str]
    context_pii_redacted_count: int
    documents_retrieved_count: int
    average_relevance_score: float
    crag_passed: bool

    # Human-in-the-Loop (HITL)
    proposed_action: ProposedAction | None
    hitl_status: str | None
    hitl_result: dict[str, Any] | None

    # Synthesis & Output Guardrails
    draft_answer: str
    verified_answer: str
    citations: list[CitationItem]
    average_entailment: float
    entailment_passed: bool
    stripped_claims_count: int

    # Telemetry & LLM failover metadata
    llm_tier_used: str
    llm_model_used: str
    llm_fallback_triggered: bool
    node_trace: list[str]
    error: str | None
