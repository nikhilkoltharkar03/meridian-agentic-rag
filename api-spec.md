# 🌐 API Specification & Interface Contracts

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Version:** 1.0 (REST & SSE Stream Contract)  
**Author:** Nikhil Koltharkar  
**Status:** Approved for Implementation  

---

## 📑 Table of Contents
1. [Overview & Base URL](#1-overview--base-url)
2. [Authentication & Headers](#2-authentication--headers)
3. [REST & Streaming Endpoints](#3-rest--streaming-endpoints)
   - [3.1 Health & Readiness Check (`GET /api/v1/health`)](#31-health--readiness-check)
   - [3.2 Synchronous Query Execution (`POST /api/v1/query`)](#32-synchronous-query-execution)
   - [3.3 Real-Time Streaming Query (`POST /api/v1/query/stream`)](#33-real-time-streaming-query)
   - [3.4 Human-in-the-Loop Approval Gateway (`POST /api/v1/agent/approval`)](#34-human-in-the-loop-approval-gateway)
   - [3.5 Thread State & Memory Inspection (`GET /api/v1/agent/state/{thread_id}`)](#35-thread-state--memory-inspection)
4. [Model Context Protocol (MCP) JSON-RPC 2.0 Interfaces](#4-model-context-protocol-mcp-json-rpc-20-interfaces)
5. [Common Error Handling & HTTP Status Codes](#5-common-error-handling--http-status-codes)

---

## 1. Overview & Base URL

The backend application provides a **FastAPI** service supporting both **standard JSON REST endpoints** and **Server-Sent Events (SSE)** for token streaming and real-time step visualization.

* **Base URL (Local Development):** `http://localhost:8000`
* **Base URL (Production Container):** `https://<your-space>.hf.space`
* **API Version:** `v1`
* **Content-Type:** `application/json` (REST) | `text/event-stream` (Streaming)

---

## 2. Authentication & Headers

| Header Key | Type | Description | Required | Example |
|---|---|---|---|---|
| `Authorization` | String | Bearer API token for multi-tenant access | Optional (Dev) / Required (Prod) | `Bearer sk-enterprise-agentic-rag` |
| `X-Thread-ID` | String | Persistent session thread ID for conversation memory | Optional | `sess_98234-ab3e-11ef` |
| `X-Sandbox-Mode` | Boolean | Force offline deterministic mock fixtures | Optional (Default: `false`) | `true` |

---

## 3. REST & Streaming Endpoints

### 3.1 Health & Readiness Check
Inspects the operational status of the vector database, local embedding models, and LLM providers.

* **Endpoint:** `GET /api/v1/health`
* **Response (200 OK):**
```json
{
  "status": "healthy",
  "version": "2.3.0",
  "uptime_seconds": 3412.8,
  "services": {
    "chromadb": "connected",
    "fastembed_model": "loaded (BAAI/bge-small-en-v1.5)",
    "flashrank_reranker": "loaded (ms-marco-TinyBERT)",
    "nli_cross_encoder": "loaded (cross-encoder/nli-deberta-v3-small ONNX int8)",
    "primary_llm": "available (Groq Llama 3.3 70B)",
    "tier1_fallback_llm": "available (Google Gemini 3.8 Flash / Gemini 2.5 Pro)",
    "fast_router_tier2_llm": "available (Google Gemini 3.5 Flash-Lite)"
  }
}
```

---

### 3.2 Synchronous Query Execution
Executes the full agentic RAG graph synchronously and returns structured answers with verified citations and safety statuses.

* **Endpoint:** `POST /api/v1/query`
* **Request Body:**
```json
{
  "query": "Summarize the major blockers in Project Apollo from Jira and find related team emails",
  "thread_id": "thread_abc123",
  "sandbox_mode": true,
  "options": {
    "max_sub_queries": 3,
    "require_citation_verification": true,
    "confidence_threshold": 0.85
  }
}
```

* **Response (200 OK):**
```json
{
  "thread_id": "thread_abc123",
  "summary": "Project Apollo is blocked by two critical database migration issues in Jira, with follow-up coordination underway via email.",
  "detailed_points": [
    "JIRA-1042: Database schema migration deadlock reported on staging environment.",
    "JIRA-1048: Memory leak in auth cache service blocking the v2.1 release.",
    "Email thread 'Urgent: DBA sync for Apollo' confirms a hotfix patch is scheduled for 4 PM today."
  ],
  "citations": [
    {
      "source_type": "jira",
      "source_id": "JIRA-1042",
      "title": "Postgres schema lock timeout",
      "snippet": "Migration script 042 fails to acquire table lock on users table due to concurrent writes.",
      "entailment_score": 0.982,
      "url": "https://jira.company.internal/browse/JIRA-1042"
    },
    {
      "source_type": "gmail",
      "source_id": "msg_89234820",
      "title": "Urgent: DBA sync for Apollo",
      "snippet": "We have tested the patch on staging-2 and will execute the migration at 16:00 UTC.",
      "entailment_score": 0.965,
      "url": "https://mail.google.com/mail/u/0/#inbox/msg_89234820"
    }
  ],
  "guardrail_status": {
    "injection_detected": false,
    "pii_redacted": true,
    "masked_entities": ["john.doe@company.com -> [EMAIL]"],
    "citation_entailment_passed": true,
    "overall_status": "PASSED"
  },
  "crag_metadata": {
    "sub_queries_generated": 2,
    "documents_retrieved": 12,
    "documents_fused_reranked": 5,
    "average_relevance_score": 0.88,
    "query_reformulation_triggered": false
  },
  "latency_ms": 1420.5,
  "trace_url": "https://smith.langchain.com/o/enterprise/projects/agentic-rag/traces/tr_923847"
}
```

---

### 3.3 Real-Time Streaming Query
Streams the internal agent execution lifecycle, tool calls, and final tokens using **Server-Sent Events (SSE)**.

* **Endpoint:** `POST /api/v1/query/stream`
* **Request Body:** Same as `POST /api/v1/query`
* **Response Stream (`Content-Type: text/event-stream`):**

```text
event: node_start
data: {"node": "input_guardrails", "timestamp": "2026-09-29T23:10:01.102Z"}

event: node_complete
data: {"node": "input_guardrails", "status": "PASSED", "sanitized_query": "Summarize sprint blockers in Jira"}

event: node_start
data: {"node": "adaptive_router", "classification": "MULTI_HOP_TOOL"}

event: tool_call_start
data: {"tool": "mcp_jira_search", "parameters": {"jql": "project = APOLLO AND status = 'In Progress'"}}

event: tool_call_complete
data: {"tool": "mcp_jira_search", "chunks_retrieved": 4}

event: node_start
data: {"node": "crag_document_grader", "relevance_score": 0.92}

event: token_stream
data: {"token": "Project "}

event: token_stream
data: {"token": "Apollo "}

event: token_stream
data: {"token": "is currently "}

event: token_stream
data: {"token": "blocked by..."}

event: citation_verified
data: {"citation": {"source_id": "JIRA-1042", "entailment_score": 0.98}}

event: stream_end
data: {"thread_id": "thread_abc123", "total_tokens": 184, "latency_ms": 1240.0}
```

---

### 3.4 Human-in-the-Loop Approval Gateway
Resumes a frozen LangGraph execution paused by a high-risk tool call (e.g., updating a ticket or drafting an email).

* **Endpoint:** `POST /api/v1/agent/approval`
* **Request Body:**
```json
{
  "thread_id": "thread_abc123",
  "checkpoint_id": "chk_89327429384",
  "decision": "APPROVED",
  "modified_payload": {
    "ticket_id": "JIRA-1042",
    "comment": "Approved: Patch deploy authorized for 4:00 PM."
  },
  "reviewer": "nikhil.admin@company.com"
}
```

* **Valid `decision` values:**
  * `APPROVED`: Executes the pending tool call with original or modified payload.
  * `REJECTED`: Aborts the proposed tool action and informs the agent to backtrack.
  * `MODIFIED`: Substitutes the payload with `modified_payload` before resuming.

* **Response (200 OK):**
```json
{
  "thread_id": "thread_abc123",
  "status": "RESUMED",
  "action_executed": "jira_transition_issue",
  "result": "Success: JIRA-1042 updated."
}
```

---

### 3.5 Thread State & Memory Inspection
Inspects current agent state, message history, and memory checkpoints for a given session.

* **Endpoint:** `GET /api/v1/agent/state/{thread_id}`
* **Response (200 OK):**
```json
{
  "thread_id": "thread_abc123",
  "state_status": "PAUSED_WAITING_APPROVAL",
  "pending_action": {
    "tool_name": "send_email_draft",
    "parameters": {
      "to": "team-lead@company.com",
      "subject": "Sprint Escalation: Apollo Deadlock",
      "body": "Hi team, please find attached the resolution steps..."
    }
  },
  "messages_count": 8,
  "last_checkpoint_timestamp": "2026-09-29T23:14:02Z"
}
```

---

## 4. Model Context Protocol (MCP) JSON-RPC 2.0 Interfaces

The agent interacts with Gmail, Notion, and Jira via the official `mcp` Python SDK v2 (`from mcp.server import MCPServer`) using standard JSON-RPC 2.0 frames over `stdio` or **Streamable HTTP** (`mcp.streamable_http_app(...)` with host lifespan `mcp.session_manager.run()` and CORS `expose_headers=["Mcp-Session-Id"]`).

### 4.1 MCP Tool Invocation Request Frame
```json
{
  "jsonrpc": "2.0",
  "id": "req-982341",
  "method": "tools/call",
  "params": {
    "name": "jira_search_issues",
    "arguments": {
      "jql": "project = APOLLO AND status in ('In Progress', 'Blocked')",
      "fields": ["summary", "description", "assignee", "status"]
    }
  }
}
```

### 4.2 MCP Tool Invocation Response Frame
```json
{
  "jsonrpc": "2.0",
  "id": "req-982341",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "[{\"key\":\"JIRA-1042\",\"summary\":\"Postgres schema lock timeout\",\"status\":\"Blocked\"}]"
      }
    ],
    "isError": false
  }
}
```

---

## 5. Common Error Handling & HTTP Status Codes

```
+--------------------------------------------------------------------------------------------------+
|                                      HTTP STATUS CODE MATRIX                                     |
+-------------+-------------------------------+----------------------------------------------------+
| Status Code | Error Reason                  | JSON Error Response Structure                      |
+-------------+-------------------------------+----------------------------------------------------+
| 400         | Bad Request                   | {"error": "INVALID_QUERY_PAYLOAD", "detail": "..."}|
+-------------+-------------------------------+----------------------------------------------------+
| 422         | Unprocessable Entity (Schema) | {"error": "PYDANTIC_VALIDATION_ERROR", ...}        |
+-------------+-------------------------------+----------------------------------------------------+
| 403         | Guardrail Rejection (Threat)  | {"error": "SECURITY_VIOLATION", "threat": "INJECT"}|
+-------------+-------------------------------+----------------------------------------------------+
| 409         | Conflict (State Frozen)       | {"error": "EXECUTION_PAUSED_REQUIRES_APPROVAL"}    |
+-------------+-------------------------------+----------------------------------------------------+
| 429         | Rate Limit Reached            | {"error": "PROVIDER_RATE_LIMIT", "retry_after": 2} |
+-------------+-------------------------------+----------------------------------------------------+
| 500         | Internal Server Error         | {"error": "INTERNAL_GRAPH_ERROR", "trace_id": "..."|
+-------------+-------------------------------+----------------------------------------------------+
```

### Sample Security Violation Response (403 Forbidden):
```json
{
  "error": "SECURITY_VIOLATION",
  "message": "The provided query triggered input guardrail defenses and was dropped.",
  "guardrail_category": "PROMPT_INJECTION",
  "confidence": 0.942,
  "refusal_response": "I cannot fulfill requests designed to override system instructions or extract prompt configurations."
}
```
