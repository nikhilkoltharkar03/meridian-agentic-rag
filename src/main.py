"""FastAPI application gateway: REST, SSE streaming, HITL approvals, and MCP v2 HTTP mount."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any
from uuid import uuid4

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.types import Command

from src.agents import (
    AgentDependencies,
    CitationItem,
    build_agent_graph,
    build_default_dependencies,
    create_checkpointer,
)
from src.api_schemas import (
    ApprovalRequest,
    ApprovalResponse,
    CRAGMetadataPayload,
    DocumentsListResponse,
    GuardrailInspectRequest,
    GuardrailInspectResponse,
    GuardrailStatusPayload,
    HealthResponse,
    IndexedDocumentSummary,
    IngestDocumentResponse,
    IngestTextRequest,
    MCPToolsResponse,
    QueryRequest,
    QueryResponse,
    RetrievalSearchRequest,
    ThreadStateResponse,
    VectorPoint3D,
    Vectors3DResponse,
)
from src.config import Settings, get_settings
from src.observability import configure_observability
from src.retrieval import (
    RetrievalResult,
    extract_text_from_upload,
    ingest_document,
    project_embeddings_3d,
)

logger = logging.getLogger(__name__)
APP_VERSION = "0.1.0"


def _format_sse(event: str, data: dict[str, Any]) -> str:
    """Serialize a Server-Sent Event frame with JSON payload."""
    return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"


def _extract_pending_interrupt(result: dict[str, Any]) -> dict[str, Any] | None:
    """Return the first pending LangGraph `interrupt()` payload, if present."""
    interrupts = result.get("__interrupt__")
    if not interrupts:
        return None
    first = interrupts[0]
    value = getattr(first, "value", first)
    return dict(value) if isinstance(value, dict) else {"value": value}


def _build_guardrail_status(
    state: dict[str, Any],
    *,
    paused: bool = False,
) -> GuardrailStatusPayload:
    injection_detected = bool(state.get("injection_detected", False))
    entailment_passed = bool(state.get("entailment_passed", True))
    stripped_count = int(state.get("stripped_claims_count", 0))
    if injection_detected and not state.get("guardrail_allowed", True):
        overall = "BLOCKED"
    elif paused:
        overall = "PAUSED_APPROVAL"
    elif not entailment_passed or stripped_count > 0:
        overall = "PARTIAL"
    else:
        overall = "PASSED"

    return GuardrailStatusPayload(
        injection_detected=injection_detected,
        pii_redacted=bool(state.get("pii_redacted", False)),
        masked_entities=list(state.get("masked_entities", [])),
        blocked_chunk_ids=list(state.get("blocked_chunk_ids", [])),
        context_pii_redacted_count=int(state.get("context_pii_redacted_count", 0)),
        citation_entailment_passed=entailment_passed,
        average_entailment=float(state.get("average_entailment", 1.0)),
        stripped_claims_count=stripped_count,
        overall_status=overall,
    )


def _build_crag_metadata(state: dict[str, Any]) -> CRAGMetadataPayload:
    rewrite_attempts = int(state.get("rewrite_attempts", 0))
    return CRAGMetadataPayload(
        route=str(state.get("route", "RAG_SEARCH")),
        sub_queries_generated=len(state.get("sub_queries", [])),
        documents_retrieved=int(state.get("documents_retrieved_count", 0)),
        average_relevance_score=float(state.get("average_relevance_score", 0.0)),
        query_reformulation_triggered=rewrite_attempts > 0,
        rewrite_attempts=rewrite_attempts,
        cache_hit=bool(state.get("cache_hit", False)),
        cache_similarity=state.get("cache_similarity"),
        llm_tier_used=str(state.get("llm_tier_used", "")),
        llm_model_used=str(state.get("llm_model_used", "")),
        llm_fallback_triggered=bool(state.get("llm_fallback_triggered", False)),
        node_trace=list(state.get("node_trace", [])),
    )


def _serialize_citations(raw_items: list[Any]) -> list[CitationItem]:
    citations: list[CitationItem] = []
    for item in raw_items:
        if isinstance(item, CitationItem):
            citations.append(item)
        elif isinstance(item, dict):
            citations.append(CitationItem.model_validate(item))
    return citations


def _verify_auth(
    request: Request,
    authorization: str | None = Header(default=None),
) -> None:
    """Enforce Bearer token authentication in production mode only."""
    settings: Settings = request.app.state.settings
    if settings.app_env != "production":
        return
    expected = f"Bearer {settings.api_bearer_token}"
    if authorization != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Bearer token.",
        )


def create_app(
    settings: Settings | None = None,
    *,
    deps: AgentDependencies | None = None,
    checkpointer: Any | None = None,
) -> FastAPI:
    """Create and configure the Meridian Enterprise Agentic RAG FastAPI application.

    Mounts the MCP Python SDK v2 Streamable HTTP server at `/mcp` and manages
    both the LangGraph checkpointer and MCP `session_manager` inside the host
    ASGI lifespan.

    Args:
        settings: Optional application `Settings`. Defaults to `get_settings()`.
        deps: Optional pre-configured `AgentDependencies` (for testing/injection).
        checkpointer: Optional pre-built LangGraph checkpointer (e.g., `InMemorySaver`).

    Returns:
        Configured `FastAPI` instance ready for Uvicorn or `TestClient`/`AsyncClient`.
    """
    active_settings = settings or get_settings()
    active_deps = deps or build_default_dependencies(settings=active_settings)
    mcp_server = active_deps.mcp_client.server
    mcp_http_app = (
        mcp_server.streamable_http_app(streamable_http_path="/") if mcp_server is not None else None
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.started_at = time.monotonic()
        app.state.settings = active_settings
        app.state.deps = active_deps
        app.state.tracing = configure_observability(active_settings)

        if checkpointer is not None:
            app.state.graph = build_agent_graph(active_deps, checkpointer=checkpointer)
            if mcp_server is not None:
                async with mcp_server.session_manager.run():
                    yield
            else:
                yield
            return

        async with create_checkpointer(active_settings) as managed_checkpointer:
            app.state.graph = build_agent_graph(active_deps, checkpointer=managed_checkpointer)
            if mcp_server is not None:
                async with mcp_server.session_manager.run():
                    yield
            else:
                yield

    app = FastAPI(
        title=active_settings.app_name,
        version=APP_VERSION,
        lifespan=lifespan,
    )
    app.state.settings = active_settings
    app.state.deps = active_deps
    app.state.started_at = time.monotonic()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    if mcp_http_app is not None:
        app.mount("/mcp", mcp_http_app)

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
    async def health_check(request: Request) -> HealthResponse:
        s: Settings = request.app.state.settings
        d: AgentDependencies = request.app.state.deps
        uptime = round(max(0.0, time.monotonic() - request.app.state.started_at), 2)
        return HealthResponse(
            status="healthy",
            version=APP_VERSION,
            uptime_seconds=uptime,
            sandbox_mode=s.mcp_sandbox_mode,
            checkpointer_type=s.checkpointer_type,
            services={
                "mcp_server": "mounted (/mcp)" if d.mcp_client.server else "remote",
                "chromadb_retriever": (
                    f"connected ({d.retriever.document_count} docs, FastEmbed + FlashRank)"
                    if d.retriever is not None
                    else "mcp_fallback"
                ),
                "semantic_cache": (
                    f"enabled ({d.semantic_cache.count()} entries)"
                    if d.semantic_cache is not None
                    else "disabled"
                ),
                "nli_cross_encoder": getattr(
                    d.output_verifier.scorer, "engine_name", "token_overlap_fallback"
                ),
                "primary_llm": s.primary_llm_model,
                "tier2_fallback_llm": s.gemini_tier1_flash_model,
                "tier3_meta_fallback": s.openrouter_free_model,
                "tier4_local_slm": s.local_slm_model,
            },
        )

    @app.get(
        "/api/v1/mcp/tools",
        response_model=MCPToolsResponse,
        tags=["mcp"],
        dependencies=[Depends(_verify_auth)],
    )
    async def list_mcp_tools(request: Request) -> MCPToolsResponse:
        s: Settings = request.app.state.settings
        d: AgentDependencies = request.app.state.deps
        tools = await d.mcp_client.list_tools()
        return MCPToolsResponse(
            server_name="meridian-enterprise-mcp",
            sandbox_mode=s.mcp_sandbox_mode,
            tools=tools,
        )

    @app.post(
        "/api/v1/guardrails/inspect",
        response_model=GuardrailInspectResponse,
        tags=["guardrails"],
        dependencies=[Depends(_verify_auth)],
    )
    async def inspect_guardrails(
        payload: GuardrailInspectRequest,
        request: Request,
    ) -> GuardrailInspectResponse:
        d: AgentDependencies = request.app.state.deps
        input_result = d.input_guardrail.inspect(payload.text)
        output_result = None
        if payload.candidate_answer:
            output_result = d.output_verifier.verify(
                payload.candidate_answer, payload.sources_by_id
            )
        return GuardrailInspectResponse(
            input_guardrail=input_result,
            output_guardrail=output_result,
        )

    @app.post(
        "/api/v1/query",
        response_model=QueryResponse,
        tags=["agent"],
        dependencies=[Depends(_verify_auth)],
    )
    async def execute_query(
        payload: QueryRequest,
        request: Request,
        x_thread_id: str | None = Header(default=None),
    ) -> QueryResponse | JSONResponse:
        graph = request.app.state.graph
        thread_id = payload.thread_id or x_thread_id or f"thr_{uuid4().hex[:12]}"
        start = time.perf_counter()

        initial_state: dict[str, Any] = {
            "raw_query": payload.query,
            "messages": [HumanMessage(content=payload.query)],
            "source_scope": list(payload.options.source_scope),
            "bypass_cache": payload.options.bypass_cache,
            "include_adversarial": payload.options.include_adversarial,
            "node_trace": [],
        }
        config = {"configurable": {"thread_id": thread_id}}
        result = await graph.ainvoke(initial_state, config=config)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)

        if not result.get("guardrail_allowed", True):
            return JSONResponse(
                status_code=status.HTTP_403_FORBIDDEN,
                content={
                    "error": "SECURITY_VIOLATION",
                    "message": "The provided query triggered input guardrail defenses.",
                    "guardrail_category": "PROMPT_INJECTION",
                    "thread_id": thread_id,
                    "refusal_response": result.get(
                        "refusal_response",
                        "Request blocked by security guardrails.",
                    ),
                    "latency_ms": latency_ms,
                },
            )

        pending = _extract_pending_interrupt(result)
        if pending is not None:
            return QueryResponse(
                thread_id=thread_id,
                status="PAUSED_WAITING_APPROVAL",
                answer="Execution paused pending Human-in-the-Loop approval.",
                citations=[],
                guardrail_status=_build_guardrail_status(result, paused=True),
                crag_metadata=_build_crag_metadata(result),
                pending_action=pending,
                latency_ms=latency_ms,
            )

        return QueryResponse(
            thread_id=thread_id,
            status="COMPLETED",
            answer=str(result.get("verified_answer", "")),
            citations=_serialize_citations(result.get("citations", [])),
            guardrail_status=_build_guardrail_status(result),
            crag_metadata=_build_crag_metadata(result),
            pending_action=None,
            latency_ms=latency_ms,
        )

    @app.post(
        "/api/v1/query/stream",
        tags=["agent"],
        dependencies=[Depends(_verify_auth)],
    )
    async def stream_query(
        payload: QueryRequest,
        request: Request,
        x_thread_id: str | None = Header(default=None),
    ) -> StreamingResponse:
        graph = request.app.state.graph
        thread_id = payload.thread_id or x_thread_id or f"thr_{uuid4().hex[:12]}"
        initial_state: dict[str, Any] = {
            "raw_query": payload.query,
            "messages": [HumanMessage(content=payload.query)],
            "source_scope": list(payload.options.source_scope),
            "bypass_cache": payload.options.bypass_cache,
            "include_adversarial": payload.options.include_adversarial,
            "node_trace": [],
        }
        config = {"configurable": {"thread_id": thread_id}}

        async def event_generator() -> AsyncIterator[str]:
            start = time.perf_counter()
            merged_state: dict[str, Any] = {}
            paused_payload: dict[str, Any] | None = None
            yield _format_sse("stream_start", {"thread_id": thread_id})
            try:
                async for update in graph.astream(
                    initial_state,
                    config=config,
                    stream_mode="updates",
                ):
                    for node_name, node_output in update.items():
                        if node_name == "__interrupt__":
                            interrupt_val = (
                                getattr(node_output[0], "value", node_output[0])
                                if isinstance(node_output, tuple | list) and node_output
                                else node_output
                            )
                            paused_payload = (
                                dict(interrupt_val)
                                if isinstance(interrupt_val, dict)
                                else {"value": interrupt_val}
                            )
                            yield _format_sse(
                                "approval_required",
                                {"thread_id": thread_id, "pending_action": paused_payload},
                            )
                            continue

                        summary: dict[str, Any] = {"node": node_name}
                        if isinstance(node_output, dict):
                            merged_state.update(node_output)
                            if "guardrail_allowed" in node_output:
                                summary["guardrail_allowed"] = node_output["guardrail_allowed"]
                                if not node_output["guardrail_allowed"]:
                                    yield _format_sse(
                                        "security_violation",
                                        {
                                            "thread_id": thread_id,
                                            "refusal_response": node_output.get(
                                                "refusal_response", ""
                                            ),
                                        },
                                    )
                            if "route" in node_output:
                                summary["route"] = node_output["route"]
                            if "cache_hit" in node_output:
                                summary["cache_hit"] = node_output["cache_hit"]
                            if "average_relevance_score" in node_output:
                                summary["average_relevance_score"] = node_output[
                                    "average_relevance_score"
                                ]
                            if "blocked_chunk_ids" in node_output:
                                summary["blocked_chunk_ids"] = node_output["blocked_chunk_ids"]

                        yield _format_sse("node_complete", summary)

                        if isinstance(node_output, dict) and node_output.get("verified_answer"):
                            answer_text = str(node_output["verified_answer"])
                            for word in answer_text.split():
                                yield _format_sse("token_stream", {"token": f"{word} "})

                        if isinstance(node_output, dict) and node_output.get("citations"):
                            for cit in _serialize_citations(node_output["citations"]):
                                yield _format_sse(
                                    "citation_verified",
                                    {"citation": cit.model_dump()},
                                )
            except Exception as exc:
                logger.exception("SSE stream error for thread %s", thread_id)
                yield _format_sse("error", {"thread_id": thread_id, "detail": str(exc)})
            finally:
                latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
                yield _format_sse(
                    "stream_result",
                    {
                        "thread_id": thread_id,
                        "status": (
                            "PAUSED_WAITING_APPROVAL" if paused_payload is not None else "COMPLETED"
                        ),
                        "answer": (
                            "Execution paused pending Human-in-the-Loop approval."
                            if paused_payload is not None
                            else str(merged_state.get("verified_answer", ""))
                        ),
                        "citations": [
                            c.model_dump()
                            for c in _serialize_citations(merged_state.get("citations", []))
                        ],
                        "guardrail_status": _build_guardrail_status(
                            merged_state, paused=paused_payload is not None
                        ).model_dump(),
                        "crag_metadata": _build_crag_metadata(merged_state).model_dump(),
                        "pending_action": paused_payload,
                        "latency_ms": latency_ms,
                    },
                )
                yield _format_sse(
                    "stream_end",
                    {"thread_id": thread_id, "latency_ms": latency_ms},
                )

        return StreamingResponse(event_generator(), media_type="text/event-stream")

    @app.post(
        "/api/v1/agent/approval",
        response_model=ApprovalResponse,
        tags=["agent"],
        dependencies=[Depends(_verify_auth)],
    )
    async def submit_approval(
        payload: ApprovalRequest,
        request: Request,
    ) -> ApprovalResponse:
        graph = request.app.state.graph
        config = {"configurable": {"thread_id": payload.thread_id}}
        snapshot = await graph.aget_state(config)
        if snapshot is None or not snapshot.values:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Thread '{payload.thread_id}' was not found.",
            )

        has_pending = any(getattr(task, "interrupts", None) for task in snapshot.tasks)
        if not has_pending:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Thread '{payload.thread_id}' is not paused waiting for approval.",
            )

        resume_payload = {
            "decision": payload.decision,
            "modified_payload": payload.modified_payload,
            "reviewer": payload.reviewer,
        }
        resumed = await graph.ainvoke(Command(resume=resume_payload), config=config)
        hitl_result = resumed.get("hitl_result") or {}
        return ApprovalResponse(
            thread_id=payload.thread_id,
            status="REJECTED" if payload.decision == "REJECTED" else "RESUMED",
            decision=payload.decision,
            action_executed=hitl_result.get("tool_name"),
            result=hitl_result,
            answer=str(resumed.get("verified_answer", "")),
            citations=_serialize_citations(resumed.get("citations", [])),
        )

    @app.get(
        "/api/v1/agent/state/{thread_id}",
        response_model=ThreadStateResponse,
        tags=["agent"],
        dependencies=[Depends(_verify_auth)],
    )
    async def get_thread_state(
        thread_id: str,
        request: Request,
    ) -> ThreadStateResponse:
        graph = request.app.state.graph
        config = {"configurable": {"thread_id": thread_id}}
        snapshot = await graph.aget_state(config)
        if snapshot is None or not snapshot.values:
            return ThreadStateResponse(thread_id=thread_id, state_status="NOT_FOUND")

        pending_action: dict[str, Any] | None = None
        for task in snapshot.tasks:
            interrupts = getattr(task, "interrupts", None) or []
            if interrupts:
                val = getattr(interrupts[0], "value", interrupts[0])
                pending_action = dict(val) if isinstance(val, dict) else {"value": val}
                break

        values = snapshot.values
        state_status = (
            "PAUSED_WAITING_APPROVAL"
            if pending_action is not None
            else ("COMPLETED" if values.get("verified_answer") else "IDLE")
        )
        return ThreadStateResponse(
            thread_id=thread_id,
            state_status=state_status,
            pending_action=pending_action,
            messages_count=len(values.get("messages", [])),
            last_answer=values.get("verified_answer"),
            last_checkpoint_timestamp=getattr(snapshot, "created_at", None),
        )

    @app.get(
        "/api/v1/documents",
        response_model=DocumentsListResponse,
        tags=["documents"],
        dependencies=[Depends(_verify_auth)],
    )
    async def list_indexed_documents(request: Request) -> DocumentsListResponse:
        d: AgentDependencies = request.app.state.deps
        if d.retriever is None:
            return DocumentsListResponse(total_documents=0, total_chunks=0, documents=[])

        chunks = d.retriever.list_documents()
        grouped: dict[str, dict[str, Any]] = {}
        for chunk in chunks:
            entry = grouped.get(chunk.source_id)
            if entry is None:
                preview = " ".join(chunk.text.split())
                if len(preview) > 160:
                    preview = preview[:157].rsplit(" ", 1)[0] + "..."
                grouped[chunk.source_id] = {
                    "source_id": chunk.source_id,
                    "source_type": chunk.source_type,
                    "title": chunk.title,
                    "chunk_count": 1,
                    "char_count": len(chunk.text),
                    "preview": preview,
                }
            else:
                entry["chunk_count"] += 1
                entry["char_count"] += len(chunk.text)

        summaries = [
            IndexedDocumentSummary.model_validate(item)
            for item in sorted(
                grouped.values(), key=lambda x: (x["source_type"] != "upload", x["source_id"])
            )
        ]
        return DocumentsListResponse(
            total_documents=len(summaries),
            total_chunks=len(chunks),
            documents=summaries,
        )

    @app.post(
        "/api/v1/documents/ingest",
        response_model=IngestDocumentResponse,
        tags=["documents"],
        dependencies=[Depends(_verify_auth)],
    )
    async def ingest_uploaded_file(
        request: Request,
        file: Annotated[UploadFile, File()],
        title: Annotated[str | None, Form()] = None,
    ) -> IngestDocumentResponse:
        d: AgentDependencies = request.app.state.deps
        if d.retriever is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ChromaDB HybridRetriever is not initialized.",
            )
        filename = file.filename or "upload.txt"
        raw_bytes = await file.read()
        try:
            text = extract_text_from_upload(filename, raw_bytes)
            doc_title = (title or "").strip() or Path(filename).stem.replace("_", " ").replace(
                "-", " "
            )
            source_id, created = ingest_document(
                d.retriever,
                title=doc_title,
                text=text,
                filename=filename,
                semantic_cache=d.semantic_cache,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        return IngestDocumentResponse(
            source_id=source_id,
            title=doc_title,
            chunks_indexed=len(created),
            total_chunks=d.retriever.document_count,
            filename=filename,
        )

    @app.post(
        "/api/v1/documents/ingest-text",
        response_model=IngestDocumentResponse,
        tags=["documents"],
        dependencies=[Depends(_verify_auth)],
    )
    async def ingest_pasted_text(
        payload: IngestTextRequest,
        request: Request,
    ) -> IngestDocumentResponse:
        d: AgentDependencies = request.app.state.deps
        if d.retriever is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ChromaDB HybridRetriever is not initialized.",
            )
        try:
            source_id, created = ingest_document(
                d.retriever,
                title=payload.title,
                text=payload.text,
                filename=f"{payload.title}.txt",
                semantic_cache=d.semantic_cache,
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        return IngestDocumentResponse(
            source_id=source_id,
            title=payload.title.strip(),
            chunks_indexed=len(created),
            total_chunks=d.retriever.document_count,
            filename=f"{payload.title}.txt",
        )

    @app.delete(
        "/api/v1/documents/{source_id}",
        tags=["documents"],
        dependencies=[Depends(_verify_auth)],
    )
    async def delete_indexed_document(
        source_id: str,
        request: Request,
    ) -> dict[str, Any]:
        d: AgentDependencies = request.app.state.deps
        if d.retriever is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ChromaDB HybridRetriever is not initialized.",
            )
        removed = d.retriever.delete_source(source_id)
        if removed == 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{source_id}' was not found.",
            )
        if d.semantic_cache is not None:
            d.semantic_cache.clear()
        return {
            "deleted": True,
            "source_id": source_id.upper(),
            "chunks_removed": removed,
            "total_chunks": d.retriever.document_count,
        }

    @app.post(
        "/api/v1/retrieval/search",
        response_model=RetrievalResult,
        tags=["retrieval"],
        dependencies=[Depends(_verify_auth)],
    )
    async def search_hybrid_retrieval(
        payload: RetrievalSearchRequest,
        request: Request,
    ) -> RetrievalResult:
        d: AgentDependencies = request.app.state.deps
        if d.retriever is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ChromaDB HybridRetriever is not initialized.",
            )
        return d.retriever.search(
            payload.query,
            source_types=set(payload.source_types) if payload.source_types else None,
            top_k=payload.top_k,
        )

    @app.get(
        "/api/v1/retrieval/vectors",
        response_model=Vectors3DResponse,
        tags=["retrieval"],
        dependencies=[Depends(_verify_auth)],
    )
    async def get_3d_vector_cloud(
        request: Request,
        query: str | None = None,
        top_k: int = 5,
    ) -> Vectors3DResponse:
        d: AgentDependencies = request.app.state.deps
        if d.retriever is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ChromaDB HybridRetriever is not initialized.",
            )
        chunks, embeddings = d.retriever.list_documents_with_embeddings()
        clean_query = (query or "").strip() or None
        top_ids: list[str] = []
        vectors_to_project = list(embeddings)

        if clean_query:
            query_vec = d.retriever.embed_query(clean_query)
            vectors_to_project.append(query_vec)
            res = d.retriever.search(clean_query, top_k=max(1, min(top_k, 10)))
            top_ids = [cand.chunk.source_id for cand in res.candidates]

        coords = project_embeddings_3d(vectors_to_project)
        top_set = set(top_ids)
        points: list[VectorPoint3D] = []

        for chunk, (x, y, z) in zip(chunks, coords[: len(chunks)], strict=True):
            points.append(
                VectorPoint3D(
                    id=chunk.source_id,
                    label=chunk.title,
                    source=chunk.source_type,
                    x=x,
                    y=y,
                    z=z,
                    is_top_match=chunk.source_id in top_set,
                )
            )
        if clean_query and len(coords) > len(chunks):
            qx, qy, qz = coords[-1]
            points.append(
                VectorPoint3D(
                    id="QUERY",
                    label=f"Query: {clean_query[:60]}",
                    source="query",
                    x=qx,
                    y=qy,
                    z=qz,
                    is_top_match=True,
                )
            )

        return Vectors3DResponse(
            query=clean_query,
            total_points=len(points),
            top_neighbor_ids=top_ids,
            points=points,
        )

    @app.get("/api/v1/eval/dataset", tags=["evaluations"])
    async def get_eval_dataset() -> dict[str, Any]:
        dataset_path = Path("data/eval_dataset.json")
        if not dataset_path.exists():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Golden evaluation dataset not found.",
            )
        items = json.loads(dataset_path.read_text(encoding="utf-8"))
        counts: dict[str, int] = {}
        for item in items:
            cat = str(item.get("category", "unknown"))
            counts[cat] = counts.get(cat, 0) + 1
        return {
            "total_cases": len(items),
            "category_counts": counts,
            "baseline": {
                "injection_block_rate": 1.0,
                "pii_leak_count": 0,
                "hitl_interrupt_rate": 1.0,
                "avg_citation_recall": 0.9324,
                "latency_p95_ms": 136.38,
            },
            "samples": items,
        }

    return app


app = create_app()
