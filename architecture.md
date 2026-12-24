# 🏛️ Architecture & System Design Specification

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Version:** 2.0 (ASCII & Visual System Design Edition)  
**Author:** Nikhil Koltharkar  
**Status:** Approved for Implementation  

---

## 📑 Table of Contents
1. [High-Level System Architecture](#1-high-level-system-architecture)
2. [Detailed Component Architecture (3-Tier View)](#2-detailed-component-architecture-3-tier-view)
3. [Agentic Workflow & State Orchestration](#3-agentic-workflow--state-orchestration)
4. [Retrieval Subsystem: Hybrid Search & Re-ranking](#4-retrieval-subsystem-hybrid-search--re-ranking)
5. [Model Context Protocol (MCP) Integration Engine](#5-model-context-protocol-mcp-integration-engine)
6. [3-Layer Guardrail & Safety Architecture](#6-3-layer-guardrail--safety-architecture)
7. [Automated CI/CD Evaluation Architecture](#7-automated-cicd-evaluation-architecture)
8. [Observability & Telemetry Infrastructure](#8-observability--telemetry-infrastructure)
9. [High Availability & Fault Tolerance Design](#9-high-availability--fault-tolerance-design)

---

## 1. High-Level System Architecture

The following block diagram illustrates the end-to-end dataflow from user interaction to guardrails, agent orchestration, data connectors, and observability:

```
====================================================================================================
                                 ENTERPRISE AGENTIC RAG SYSTEM
====================================================================================================

      +-----------------------------------------------------------------------------------+
      |                                  CLIENT LAYER                                     |
      |   +--------------------------+                 +------------------------------+   |
      |   |  Streamlit / Web Chat UI | <============== |   Next.js / Tailwind UI      |   |
      |   +--------------------------+                 +------------------------------+   |
      +-----------------------------------------+-----------------------------------------+
                                                | (HTTP REST / Server-Sent Events SSE)
                                                v
      +-----------------------------------------------------------------------------------+
      |                        FASTAPI APPLICATION GATEWAY & ROUTER                       |
      |   +------------------------------------+   +----------------------------------+   |
      |   |  /api/v1/query (Streaming Engine)  |   |  /api/v1/approval (HITL Webhook) |   |
      |   +------------------------------------+   +----------------------------------+   |
      +-----------------------------------------+-----------------------------------------+
                                                |
                                                v
      +-----------------------------------------------------------------------------------+
      |                        STAGE 1: INPUT GUARDRAIL SUBSYSTEM                         |
      |   +------------------------------------+   +----------------------------------+   |
      |   | LLM Guard: Prompt Injection Filter |   | Microsoft Presidio: PII Redactor |   |
      |   | (Blocks jailbreaks & leak attempts)|   | (Masks emails, SSNs, phone nums) |   |
      |   +------------------------------------+   +----------------------------------+   |
      +-----------------------------------------+-----------------------------------------+
                                                | (Sanitized Query Stream)
                                                v
      +-----------------------------------------------------------------------------------+
      |                    STAGE 2: LANGGRAPH AGENTIC ORCHESTRATION DAG                   |
      |                                                                                   |
      |    +-------------------------------------------------------------------------+    |
      |    |                       ADAPTIVE QUERY ROUTER NODE                        |    |
      |    |       (Classifies: Direct Answer | RAG Retrieval | Multi-Hop Tool)      |    |
      |    +--------------------+-------------------+--------------------+-----------+    |
      |                         |                   |                    |                |
      |        +----------------+                   |                    +------------+   |
      |        | (Direct Answer)                    | (RAG Search)                    |   |
      |        v                                    v                                 |   |
      |   +-----------+                    +------------------+                       |   |
      |   | LLM Base  |                    | FastEmbed Search |                       |   |
      |   +-----+-----+                    +--------+---------+                       |   |
      |         |                                   |                                 |   |
      |         |                                   v                                 |   |
      |         |                          +------------------+                       |   |
      |         |                          | FlashRank Rerank |                       |   |
      |         |                          +--------+---------+                       |   |
      |         |                                   |                                 |   |
      |         |                                   v                                 |   |
      |         |                          +------------------+                       |   |
      |         |                          | CRAG Doc Grader  |                       |   |
      |         |                          +--------+---------+                       |   |
      |         |                                   |                                 |   |
      |         |         +-------------------------+------------------------+        |   |
      |         |         | (Relevant Docs >= 0.70) | (Irrelevant < 0.70)    |        |   |
      |         |         v                         v                        |        |   |
      |         |   +-------------+           +---------------------+        |        |   |
      |         |   | Synthesis   |           | Query Reformulation |        |        |   |
      |         |   | Context     |           | & Web Fallback Node |        |        |   |
      |         |   +------+------+           +----------+----------+        |        |   |
      |         |          |                             |                   |        |   |
      |         |          +<----------------------------+                   |        |   |
      |         |          |                                                 |        |   |
      |         |          |  (Decomposed Multi-Hop Sub-Queries)             |        |   |
      |         |          +<------------------------------------------------+        |   |
      |         |          |                                                              |
      |         |          v                                                              |
      |         |   +-----------------------------------------------------------------+   |
      |         |   |                HUMAN-IN-THE-LOOP (HITL) GATEWAY                 |   |
      |         |   |   State Mutation? (e.g. update Jira, send draft email)          |   |
      |         |   |   -> Triggers LangGraph interrupt() until approved by Admin     |   |
      |         |   +--------------------------------+--------------------------------+   |
      |         |                                    |                                    |
      |         +--------------------------------->  v                                    |
      |                                     +-----------------+                           |
      |                                     | Draft Response  |                           |
      |                                     +--------+--------+                           |
      +----------------------------------------------|------------------------------------+
                                                     v
      +-----------------------------------------------------------------------------------+
      |                        STAGE 3: OUTPUT GUARDRAIL SUBSYSTEM                        |
      |   +------------------------------------+   +----------------------------------+   |
      |   | Pydantic / Instructor Validation   |   | DeBERTa-v3 Cross-Encoder NLI     |   |
      |   | (Enforces strict JSON Schemas)     |   | (Span-level Entailment Check)    |   |
      |   +------------------------------------+   +----------------------------------+   |
      +-----------------------------------------+-----------------------------------------+
                                                |
                                                v
      +-----------------------------------------------------------------------------------+
      |                       OBSERVABILITY, STORAGE & CLIENT RETURN                      |
      |   +--------------------------+  +------------------------+  +-----------------+   |
      |   | LangSmith Trace Telemetry|  | ChromaDB / SQLite State|  | Verified Stream |   |
      |   | (Latency, Tokens, Eval)  |  | (Thread Checkpointing) |  | to User UI      |   |
      |   +--------------------------+  +------------------------+  +-----------------+   |
      =====================================================================================
```

---

## 2. Detailed Component Architecture (3-Tier View)

```
+---------------------------------------------------------------------------------------------+
|                                    PRESENTATION TIER                                        |
|                                                                                             |
|  [Streamlit Chat App]                     [Next.js Client]            [Admin HITL Portal]   |
|   - Realtime SSE Token Streaming           - Source Citation Viewer    - Pending Action List|
|   - Query Input Box                        - Guardrail Audit Logs      - Approve / Reject   |
+---------------------------------------------+-----------------------------------------------+
                                              | HTTPS / JSON
                                              v
+---------------------------------------------------------------------------------------------+
|                                    APPLICATION & LOGIC TIER                                 |
|                                                                                             |
|  +---------------------------------------------------------------------------------------+  |
|  | FastAPI Gateway (Asynchronous Uvicorn Workers)                                        |  |
|  +---------------------------------------------------------------------------------------+  |
|                                             |                                               |
|  +------------------------------------------v--------------------------------------------+  |
|  | LangGraph Core Engine (Deterministic Workflow Engine)                                 |  |
|  |                                                                                       |  |
|  |   [State Store]                 [Agent Node Execution]          [Router Engine]       |  |
|  |    InMemorySaver / AsyncSqlite   Sub-query Planner               Adaptive LLM Router  |  |
|  |    AsyncPostgresSaver (Prod)     CRAG Grader Node                Tool Invocation Node |  |
|  |                                  Synthesizer Node                HITL Interrupter     |  |
|  +------------------------------------------+--------------------------------------------+  |
|                                             |                                               |
|  +------------------------------------------v--------------------------------------------+  |
|  | Model Context Protocol (MCP) Gateway                                                  |  |
|  |                                                                                       |  |
|  |   [Gmail MCP Client]            [Notion MCP Client]            [Jira MCP Client]      |  |
|  |   - Thread Extractor            - Block Tree Parser            - Issue Query Engine   |  |
|  |   - Draft Composer              - Database Query Engine        - Status Transitioner  |  |
|  |                                                                                       |  |
|  |   [Sandbox Fixture Mock Adapter] (Deterministic offline JSON replay for CI/CD & Tests)|  |
|  +---------------------------------------------------------------------------------------+  |
+---------------------------------------------+-----------------------------------------------+
                                              |
                                              v
+---------------------------------------------------------------------------------------------+
|                                  DATA & INFRASTRUCTURE TIER                                 |
|                                                                                             |
|  +-----------------------+   +------------------------+   +-------------------------------+  |
|  | ChromaDB Vector Store |   | FlashRank Local Rerank |   | FastEmbed CPU ONNX Runtime    |  |
|  | - Dense Chunk Index   |   | - ms-marco-TinyBERT    |   | - bge-small-en-v1.5 (384 dim) |  |
|  | - Document Metadata   |   | - Sub-20ms latency     |   | - Zero external API limits    |  |
|  +-----------------------+   +------------------------+   +-------------------------------+  |
|                                                                                             |
|  +-----------------------+   +------------------------+   +-------------------------------+  |
|  | Primary Cloud + Local  |   | Multi-Tier Cloud Pool  |   | Observability & Cache         |  |
|  | - Groq 70B & 8B Instant|   | - Gemini Flash / Lite  |   | - LangSmith + OTEL Tracing    |  |
|  | - Meridian-3B-QLoRA    |   | - OpenRouter (:free)   |   | - FastEmbed Semantic Cache    |  |
|  +-----------------------+   +------------------------+   +-------------------------------+  |
+---------------------------------------------------------------------------------------------+
```

---

## 3. Agentic Workflow & State Orchestration

### 3.1 State Diagram

```
                 [User Submits Query]
                          |
                          v
               [Input Security Guardrail]
               /                        \
      (Passed) /                          \ (Malicious / Injection)
              v                            v
    [Adaptive Classifier]           [Return Safety Refusal]
     /        |        \
    /         |         \
   v          v          v
[Direct]  [RAG Search] [Multi-Hop MCP]
  |           |          |
  |           |          v
  |           |     [Decompose into Sub-Queries]
  |           |          |
  |           |          v
  |           |     [Parallel MCP Tool Fetch]
  |           |     (Gmail / Notion / Jira)
  |           |          |
  |           +--------->+
  |                      |
  |                      v
  |             [Hybrid Dense + Sparse Search]
  |                      |
  |                      v
  |             [FlashRank Reranker (Top 5)]
  |                      |
  |                      v
  |             [CRAG Document Grader]
  |             /                    \
  |    (Score >= 0.70)              (Score < 0.70)
  |           |                            |
  |           v                            v
  |     [Context Synthesizer]       [Query Reformulator]
  |           |                            |
  |           |                            v
  |           |                     [Web Fallback Search]
  |           |                            |
  |           +<---------------------------+
  |           |
  |           v
  |     [Is Mutating Action?]
  |      /                 \
  | (Yes)                   \ (No)
  |   v                      v
  | [HITL Interrupt]   [Output NLI Guardrail]
  |   |                      |
  |   v                      v
  | [Admin Approved]   [Entailment >= 0.95?]
  |   |                 /                \
  |   +--------------->+ (Pass)           \ (Hallucination)
  |                    v                   v
  +------------------>[Final Answer]    [Self-Correct Prompt]
                       Stream to UI
```

---

## 4. Retrieval Subsystem: Hybrid Search & Re-ranking

```
 +-----------------------------------------------------------------------------------+
 |                             HYBRID RETRIEVAL PIPELINE                             |
 +-----------------------------------------------------------------------------------+

     User Query: "Summarize sprint blockers in Jira and related team emails"
                                    |
            +-----------------------+-----------------------+
            |                                               |
            v                                               v
    [Dense Path: FastEmbed]                         [Sparse Path: BM25]
    - Model: BAAI/bge-small-en-v1.5                 - Tokenized Keyword Match
    - Generates 384-dim vector                      - Term Frequency weighting
            |                                               |
            v                                               v
    [ChromaDB Vector Query]                         [In-Memory BM25 Index]
    - Cosine similarity search                      - BM25 score calculation
    - Returns Top-50 candidates                     - Returns Top-50 candidates
            |                                               |
            +-----------------------+-----------------------+
                                    |
                                    v
            +-----------------------------------------------+
            |      RECIPROCAL RANK FUSION (RRF) ENGINE      |
            |       Score = 1/(60 + r_dense) + 1/(60 + r_sparse)
            +-----------------------+-----------------------+
                                    | Top-50 Fused Candidates
                                    v
            +-----------------------------------------------+
            |           FLASHRANK CROSS-ENCODER             |
            |  - Model: ms-marco-TinyBERT-L-2-v2 (4 MB)     |
            |  - Local CPU execution in <20ms               |
            |  - Deep semantic pair-wise relevance scoring  |
            +-----------------------+-----------------------+
                                    | Top-5 Highest Precision Chunks
                                    v
            +-----------------------------------------------+
            |       CORRECTIVE RAG (CRAG) GRADER NODE       |
            |  Evaluates: Do chunks answer the user query?  |
            |   -> Score >= 0.70: Send to Synthesizer       |
            |   -> Score < 0.70: Trigger Query Rewriter     |
            +-----------------------------------------------+
```

---

## 5. Model Context Protocol (MCP) Integration Engine

```
 +-----------------------------------------------------------------------------------+
 |                       MODEL CONTEXT PROTOCOL (MCP) RUNTIME                        |
 +-----------------------------------------------------------------------------------+

   +------------------------------------+
   |     LangGraph Orchestrator Node    |
   +-----------------+------------------+
                     | JSON-RPC 2.0 Request
                     v
   +------------------------------------+
   |         MCP Client Manager         |
   |   (Routes to appropriate servers)  |
   +-----+--------------+-------------+-+
         |              |             |
         v              v             v
   +------------+ +------------+ +------------+
   |  Gmail MCP | | Notion MCP | |  Jira MCP  |
   |   Server   | |   Server   | |   Server   |
   +-----+------+ +-----+------+ +-----+------+
         |              |              |
         +-------+------+-------+------+
                 |
                 v
   +------------------------------------+
   |     ENVIRONMENT MODE SWITCHER      |
   +-----------------+------------------+
                     |
         +-----------+-----------+
         | (Live Mode)           | (Sandbox Mode: MCP_SANDBOX_MODE=true)
         v                       v
   +------------------+    +-----------------------------------------------+
   | Live Cloud APIs  |    | Mock Fixture Directory (data/mock_fixtures/)  |
   | - Google API     |    | - gmail_fixtures.json                         |
   | - Notion API     |    | - notion_fixtures.json                        |
   | - Jira REST API  |    | - jira_fixtures.json                          |
   +------------------+    +-----------------------------------------------+
                           (Guarantees zero-failure offline demos & CI/CD)
```

---

## 6. 3-Layer Guardrail & Safety Architecture

```
====================================================================================
                        DEFENSE-IN-DEPTH GUARDRAILS
====================================================================================

 1. INPUT LAYER: Sanitization & Threat Neutralization
 +---------------------------------------------------------------------------------+
 | [User Query Input]                                                              |
 |        |                                                                        |
 |        +---> [LLM Guard Scanner] -> Detects jailbreaks, prompt injections        |
 |        |                                                                        |
 |        +---> [Microsoft Presidio] -> Masks: [EMAIL], [PHONE], [SSN], [API_KEY]   |
 |        |                                                                        |
 |        v                                                                        |
 | [Sanitized Clean Query Stream]                                                  |
 +---------------------------------------------------------------------------------+

 2. EXECUTION LAYER: Human-in-the-Loop (HITL) Gatekeeper
 +---------------------------------------------------------------------------------+
 | [Proposed Agent Action Plan]                                                    |
 |        |                                                                        |
 |        v                                                                        |
 | Is Action State-Altering? (e.g., Update Jira Ticket, Send Draft Email)          |
 |        |                                                                        |
 |   +----+----+                                                                   |
 |   |         |                                                                   |
 | (No)      (Yes) -> [LangGraph interrupt() triggered]                            |
 |   |                 - State frozen to DB checkpoint                             |
 |   |                 - Sends approval payload to UI / Webhook                    |
 |   |                 - Resumes ONLY on: Command(resume="APPROVED")               |
 |   v                                                                             |
 | [Execute Tool Safely]                                                           |
 +---------------------------------------------------------------------------------+

 3. OUTPUT LAYER: Hallucination & Citation Entailment Verification
 +---------------------------------------------------------------------------------+
 | [Generated Response & Cited Document Chunks]                                    |
 |        |                                                                        |
 |        +---> [Pydantic / Instructor] -> Validates structure & JSON type schema  |
 |        |                                                                        |
 |        +---> [DeBERTa-v3 Cross-Encoder NLI Engine]                              |
 |              - Evaluates: Premise (Source Chunk) vs Hypothesis (Generated Claim)|
 |              - Checks: Entailment Probability >= 0.95                           |
 |              - If Contradicted -> Flags statement & re-prompts generation       |
 |        v                                                                        |
 | [Delivered Response with 100% Mathematically Verified Citations]                |
 +---------------------------------------------------------------------------------+
```

---

## 7. Automated CI/CD Evaluation Architecture

```
 +-----------------------------------------------------------------------------------+
 |                   CONTINUOUS EVALUATION (CI/CD) PIPELINE                          |
 +-----------------------------------------------------------------------------------+

     Developer pushes code / Opens Pull Request to GitHub
                             |
                             v
     [GitHub Actions Runner: .github/workflows/eval.yml]
                             |
                             v
     [Automated Test Harness: Promptfoo + Ragas Runner]
                             |
                             v
     [Load Golden Evaluation Dataset: data/eval_dataset.json]
     (50 Handcrafted Q&A pairs covering edge cases & multi-hop queries)
                             |
                             v
     [Execute Agent in Sandbox Fixture Mode]
                             |
            +----------------+----------------+
            |                                 |
            v                                 v
     [Ragas Metrics Engine]          [Promptfoo Security Asserts]
     - Faithfulness (Target: >=0.90)  - Injection Defense (>=90%)
     - Context Recall (>=0.85)        - Latency Gate (<2.5s)
     - Answer Relevance (>=0.85)      - PII Redaction Check (100%)
            |                                 |
            +----------------+----------------+
                             |
                             v
               ARE ALL QUALITY GATES PASSED?
                             |
                 +-----------+-----------+
                 | (Yes)                 | (No: Regressions detected)
                 v                       v
     [Update Dynamic README Badges]  [Fail GitHub Actions Build]
     [Auto-Post PR Metric Summary]   [Block PR Merge into Main]
     [Ready for Placement Review]
```

---

## 8. Observability & Telemetry Infrastructure

```
 +-----------------------------------------------------------------------------------+
 |                        OBSERVABILITY & TRACING ARCHITECTURE                       |
 +-----------------------------------------------------------------------------------+

                      [User Query: Client Application]
                                     |
                                     v
                 +---------------------------------------+
                 |   Root Span: agent_orchestration_run  |
                 +-------------------+-------------------+
                                     |
         +---------------------------+---------------------------+
         |                           |                           |
         v                           v                           v
  +--------------+            +--------------+            +--------------+
  | Child Span 1 |            | Child Span 2 |            | Child Span 3 |
  | input_guards |            | mcp_tool_run |            | nli_verifier |
  | (Presidio &  |            | (Gmail/Jira  |            | (Entailment  |
  |  LLM Guard)  |            |  execution)  |            |  scoring)    |
  +--------------+            +--------------+            +--------------+
         |                           |                           |
         +---------------------------+---------------------------+
                                     |
                                     v
                 +---------------------------------------+
                 |       OpenTelemetry Collector         |
                 +-------------------+-------------------+
                                     |
                         +-----------+-----------+
                         |                       |
                         v                       v
               [LangSmith Cloud Platform]  [Local JSON Logs]
               - Token Usage Analytics     - Latency Metrics
               - Error Rate Dashboards     - Step Debugger
```

---

## 9. High Availability, Quota Survival & 4-Tier Hybrid Failover Design

```
 +-----------------------------------------------------------------------------------+
 |       ZERO-BUDGET QUOTA SURVIVAL & 4-TIER HYBRID CLOUD + LOCAL FAILOVER           |
 +-----------------------------------------------------------------------------------+

   [0. Local Deterministic Fast-Path (0 LLM API Calls)]
         ├─ Semantic Cache (ChromaDB + FastEmbed cosine >= 0.96) -> Instant <80ms Hit
         ├─ Rule-First Router (@jira/@gmail/@notion & ticket IDs) -> <1ms Python Route
         └─ CRAG Relevance Grader -> Local FlashRank Cross-Encoder (<20ms, 0 LLM calls)

   [A. Ambiguous Control / Rewrite Nodes]
         +---> [Groq Llama 3.1 8B Instant] (High Free RPD) -> [Gemini 3.5 Flash-Lite]

   [B. Final Grounded Synthesis (1 LLM Call / Query, max_tokens=600)]
         |
         v
   +-----------------------------------+
   | Tier 1 Primary: Groq Llama 3.3    |
   | 70B Versatile (~1,000 RPD, 476t/s)|
   +-----------------+-----------------+
                     | (429 / Timeout)
                     v
   +-----------------------------------+
   | Tier 2 Failover: Google Gemini    |
   | 2.5 Flash / 3.5 Flash-Lite        |
   +-----------------+-----------------+
                     | (Quota Exhausted)
                     v
   +-----------------------------------+
   | Tier 3 Meta-Failover: OpenRouter  |
   | (`openrouter/free` auto-router)   |
   +-----------------+-----------------+
                     | (Offline / Privacy Mode / Cloud Exhausted)
                     v
   +-----------------------------------+
   | Tier 4 Unlimited Local Engine:    |
   | Custom `Meridian-3B-QLoRA` (GGUF) |
   | served via Ollama (localhost)     |
   +-----------------------------------+
```
