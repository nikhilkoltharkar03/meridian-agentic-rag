# 🛠️ Technology Stack & Tooling Architecture

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Version:** 1.0 (Production Specification)  
**Author:** Nikhil Koltharkar  
**Status:** Approved for Implementation  

---

## 📑 Table of Contents
1. [Tech Stack Matrix & Rationale](#1-tech-stack-matrix--rationale)
2. [Layer-by-Layer Technology Breakdown](#2-layer-by-layer-technology-breakdown)
   - [2.1 Agent Orchestration & Core Framework](#21-agent-orchestration--core-framework)
   - [2.2 Inference & Embedding Models](#22-inference--embedding-models)
   - [2.3 Vector Database & Retrieval Engine](#23-vector-database--retrieval-engine)
   - [2.4 Tool Integration & Model Context Protocol (MCP)](#24-tool-integration--model-context-protocol-mcp)
   - [2.5 Guardrails & Safety Engineering](#25-guardrails--safety-engineering)
   - [2.6 Automated Evaluation & Benchmarking](#26-automated-evaluation--benchmarking)
   - [2.7 Observability & Telemetry](#27-observability--telemetry)
   - [2.8 Backend, Presentation & Deployment](#28-backend-presentation--deployment)
3. [Component Trade-off & Decision Log](#3-component-trade-off--decision-log)
4. [Hardware & Runtime Resource Budget](#4-hardware--runtime-resource-budget)

---

## 1. Tech Stack Matrix & Rationale

| Layer | Technology Selected | Version / Artifact | Primary Purpose | Key Advantage over Alternatives |
|---|---|---|---|---|
| **Agent Orchestrator** | **LangGraph** | `^1.0.8` | Cyclic state graph & HITL coordination | Native `interrupt()` checkpoints vs AutoGen / CrewAI brittle state loops |
| **Primary Cloud LLM** | **Groq Llama 3.3 70B + 8B** | `llama-3.3-70b-versatile`, `llama-3.1-8b-instant` | Fast synthesis (70B) & control nodes (8B) | ~476 tok/s, ~1,000 RPD (70B) + high RPD headroom (8B) |
| **Cloud Failover Pool** | **Gemini + OpenRouter** | `gemini-2.5-flash`, `gemini-3.5-flash-lite`, `openrouter/free` | Multi-provider failover & Ragas judge | Independent free quotas + cross-provider judging |
| **Custom Local SLM** | **Meridian-3B-QLoRA (Ollama)** | `Qwen2.5-3B-Instruct` QLoRA (`GGUF Q4_K_M`) | Unlimited offline/privacy fallback & thesis ablation | \$0 unlimited local inference via Unsloth QLoRA + Ollama |
| **Dense Embeddings** | **FastEmbed** | `bge-small-en-v1.5` | 384-dimensional dense vector embeddings | ONNX runtime executed on CPU (<150MB RAM), zero API limits |
| **Sparse Retrieval** | **rank-bm25** | `BM25Okapi` | Keyword frequency & exact match scoring | Lightweight, complimentary to semantic dense search |
| **Cross-Encoder Reranker**| **FlashRank** | `ms-marco-TinyBERT-L-2-v2` | Pairwise reranking (Top 50 → Top 5) | Ultra-lightweight (4MB), runs locally in <20ms on CPU |
| **Vector Database** | **ChromaDB** | `^1.0.0` | Embedded vector indexing & metadata store | Zero-config `PersistentClient` (`chroma.sqlite3` + HNSW binary segments) |
| **Tool Protocol** | **Model Context Protocol (MCP)**| `mcp` SDK v2 (`MCPServer`) | Unified tool calling (Gmail, Notion, Jira) | Official `MCPServer` SDK supporting `stdio` & Streamable HTTP transports |
| **Input Guardrails** | **LLM Guard + Presidio** | `llm-guard`, `presidio-analyzer` | Injection detection & PII redaction | Sub-50ms regex + small ONNX classifier, 10x faster than Guardrails AI |
| **Citation Entailment**| **Cross-Encoder NLI (ONNX)** | `cross-encoder/nli-deberta-v3-small` | Claim-to-source premise verification | Quantized int8 ONNX model mathematically verifies citations (<15ms/claim) |
| **Schema Validation** | **Pydantic + Instructor** | `pydantic^2.11`, `pydantic-settings^2.8`, `instructor^1.7` | Strict output format, config & JSON schema | Unified `instructor.from_provider(...)` API across Groq & Gemini |
| **Evaluation Framework**| **Promptfoo + Ragas** | `promptfoo^0.105`, `ragas^0.2.15` | CI/CD evaluation + RAG Red-Teaming | `EvaluationDataset` + Promptfoo `indirect-prompt-injection` & PR gates |
| **Observability** | **LangSmith** | `langsmith^0.3` (`LANGSMITH_TRACING`) | Tracing, latency metrics & OTEL spans | 1-line `langsmith.integrations.otel.configure()` & trace trees |
| **Backend API** | **FastAPI + Uvicorn** | `fastapi^0.115`, `uvicorn^0.34` | High-performance async REST & SSE stream | Python native async support with lifespan-managed MCP mounts |
| **Presentation UI** | **Next.js 16 + Tailwind v4** | Next.js 16 (React 19.2) / Shadcn UI | Recruiter demo frontend & HITL dashboard | Turbopack default, Tailwind v4 `@theme inline`, SSE streaming & citations |
| **Container & CI/CD** | **Docker + GitHub Actions** | Docker Alpine / GitHub Actions | Deployment & automated CI testing pipeline | Public repo free unlimited CI minutes; runs anywhere |

---

## 2. Layer-by-Layer Technology Breakdown

### 2.1 Agent Orchestration & Core Framework
* **LangGraph (`v1.0.8+`):**
  * **Why:** Unlike standard sequential chains, LangGraph allows modeling multi-step workflows as a stateful Directed Graph with cyclic feedback loops (essential for Corrective RAG self-correction).
  * **Key Feature:** Native `interrupt()` and `Command(resume=...)` support (via `langgraph.types`) for Human-in-the-Loop approval before destructive actions.
  * **Persistence Layer:** `InMemorySaver` / `AsyncSqliteSaver` (`aiosqlite`) for non-blocking local development and CI; `AsyncPostgresSaver` (`psycopg` async pool on Supabase free tier) for production deployments.

### 2.2 Inference, Quota Survival & Custom Local SLM (`Meridian-3B-QLoRA`)
* **Local-First Quota Conservation (Cuts ~6 Calls/Query Down to 1 Call):**
  * **Semantic Response Cache:** ChromaDB `semantic_cache` collection via local `FastEmbed` (`cosine >= 0.96`) returns repeat/demo answers in `<80ms` with **0 LLM calls**.
  * **Rule-First Routing & FlashRank CRAG:** Deterministic routing for `@source`/ticket IDs (`<1ms`) + using `FlashRank` cross-encoder scores directly as the CRAG threshold (`<0.70`) eliminates 1–5 LLM grading calls per query.
* **Tier 1 Primary Cloud: Groq (`llama-3.3-70b-versatile` + `llama-3.1-8b-instant`)**
  * `70B` handles final grounded synthesis (~476 tok/s, ~1,000 RPD, capped at `max_tokens=600`); `8B Instant` handles ambiguous routing/query rewrites with significantly higher daily quota.
* **Tier 2 & 3 Cloud Failover: Google Gemini (`gemini-2.5-flash` / `gemini-3.5-flash-lite`) $\rightarrow$ OpenRouter (`openrouter/free`)**
  * Seamless failover via LangChain `with_fallbacks` and cross-provider Ragas judging (so generator and judge don't compete for the same RPM bucket).
* **Tier 4 Unlimited Local / Privacy Mode: Custom Fine-Tuned `Meridian-3B-QLoRA` (Ollama)**
  * Fine-tuned from `Qwen/Qwen2.5-3B-Instruct` for free on Google Colab T4 using **Unsloth + TRL QLoRA** on ~1,500 citation-grounded RAG samples, quantized to **`GGUF Q4_K_M` (~1.9 GB)**, and served locally at `http://localhost:11434/v1` (see `docs/fine-tuning-spec.md`).
* **Embedding Model: FastEmbed (`BAAI/bge-small-en-v1.5`)**
  * High MTEB retrieval performance in a compact 384-dimensional representation.
  * Executed directly in-memory via ONNX Runtime on CPU with zero network latency.

### 2.3 Vector Database & Retrieval Engine
* **Hybrid Retrieval (Dense + Sparse):**
  * **Dense Index:** ChromaDB `v1.0+` via `chromadb.PersistentClient(path="./chroma_data")` backed by `chroma.sqlite3` and HNSW cosine distance segments.
  * **Sparse Index:** BM25Okapi for keyword matching and exact identifier queries (e.g., ticket keys like `PROJ-1042`).
  * **Reciprocal Rank Fusion (RRF):** Blends dense and sparse rankings with a $k=60$ smoothing constant.
* **FlashRank Local Reranker:**
  * Uses the quantized `ms-marco-TinyBERT-L-2-v2` cross-encoder.
  * Filters 50 candidate passages down to the top 5 highest-relevance chunks in $<20\text{ms}$.

### 2.4 Tool Integration & Model Context Protocol (MCP)
* **Model Context Protocol Python SDK v2 (`from mcp.server import MCPServer`):**
  * Standardized JSON-RPC 2.0 communication over `stdio` and **Streamable HTTP** (`mcp.streamable_http_app(...)` with `TransportSecuritySettings`).
  * Mounted into FastAPI/Starlette via host `lifespan` (`async with mcp.session_manager.run():`) with CORS `expose_headers=["Mcp-Session-Id"]`.
  * Decouples tool execution from the agent codebase using declarative `@mcp.tool()` definitions.
* **MCP Server Integrations:**
  * **Gmail Server:** Search threads, parse email bodies, create draft emails.
  * **Notion Server:** Query workspace databases, retrieve block hierarchies.
  * **Jira Server:** Search active sprint issues via JQL, update issue status.
  * **Sandbox Mock Engine:** JSON-backed fixture replays with schema validation enabling offline demos and deterministic CI test runs.

### 2.5 Guardrails & Safety Engineering
* **Input Guardrail Layer:**
  * **LLM Guard:** Scans raw user inputs for jailbreaks, prompt injections, and off-topic prompts in sub-50ms.
  * **Microsoft Presidio:** Detects and masks Personally Identifiable Information (PII) like emails, phone numbers, and SSNs before processing.
* **Human-in-the-Loop (HITL) Layer:**
  * Freezes agent state when a state-altering action (e.g., modifying a ticket or sending an email) is planned.
  * Requires explicit human approval via API/UI to proceed.
* **Output Entailment Layer:**
  * **DeBERTa-v3-small NLI Cross-Encoder (ONNX int8):** Computes mathematical entailment probabilities between generated statements and source citations in $<15\text{ms}$ per sentence on CPU.
  * **Pydantic v2 (`^2.11`) + Instructor (`^1.7`):** Enforces strict structured JSON schemas on all agent outputs via the unified `instructor.from_provider("groq/llama-3.3-70b-versatile")` / `instructor.from_provider("google/gemini-2.5-flash")` interface.

### 2.6 Automated Evaluation & Benchmarking
* **Ragas Metrics Suite (`^0.2.15+`):**
  * Uses `EvaluationDataset` and `SingleTurnSample` with class-based metrics (`Faithfulness()`, `LLMContextRecall()`, `FactualCorrectness()`) wrapped via `LangchainLLMWrapper`.
* **Promptfoo Red-Teaming & Testing (`^0.105+`):**
  * Runs automated RAG assertions (`context-faithfulness`, `context-recall` via `contextTransform: 'output.context'`) and red-team suites (`indirect-prompt-injection` against retrieved `{{context}}`, `pii:direct`, `rbac`, and `jailbreak-templates`) in CI/CD.
* **50-Pair Golden Dataset:**
  * Version-controlled ground-truth Q&A set covering single-hop, multi-hop, CRAG edge cases, and direct/indirect adversarial queries.

### 2.7 Observability & Telemetry
* **LangSmith Cloud Platform (`^0.3+`):**
  * Configured via recommended `LANGSMITH_TRACING=true`, `LANGSMITH_API_KEY`, and `LANGSMITH_OTEL_ENABLED=true` environment variables for full multi-agent trace trees.
* **OpenTelemetry Integration:**
  * Enabled via `from langsmith.integrations.otel import configure; configure()` for zero-boilerplate standardized telemetry spans.

### 2.8 Backend, Presentation & Deployment
* **Backend:** FastAPI (`^0.115`) with asynchronous Uvicorn (`^0.34`) workers, lifespan-managed MCP mounts, and Server-Sent Events (SSE) for streaming responses.
* **Frontend:** **Next.js 16** (React 19.2, Turbopack default, async Request APIs, `proxy.ts`, **Tailwind CSS v4** `@theme inline`, Shadcn/UI, `motion/react`) with real-time token streaming, citation proof panels, and an administrative HITL review card.
* **Deployment:** Dockerized container hosted on Hugging Face Spaces (free tier) or Render.

---

## 3. Component Trade-off & Decision Log

```
+------------------------------------------------------------------------------------------------------+
|                                    ARCHITECTURAL DECISION MATRIX                                     |
+----------------------+--------------------------+-------------------------+--------------------------+
| Component Area       | Selected Technology      | Considered Alternative  | Deciding Factor          |
+----------------------+--------------------------+-------------------------+--------------------------+
| Agent Framework      | LangGraph                | CrewAI / AutoGen        | Deterministic DAG states |
|                      |                          |                         | & native HITL interrupts |
+----------------------+--------------------------+-------------------------+--------------------------+
| Inference Engine     | Groq Llama 3.3 70B       | OpenAI GPT-4o           | Extreme speed (476 tok/s)|
|                      |                          |                         | & zero cost on free tier |
+----------------------+--------------------------+-------------------------+--------------------------+
| Embedding Engine     | FastEmbed (bge-small)    | OpenAI text-embed-3     | CPU ONNX local execution;|
|                      |                          |                         | no external API limits   |
+----------------------+--------------------------+-------------------------+--------------------------+
| Reranker             | FlashRank (TinyBERT)     | Cohere Rerank API       | Sub-20ms local execution |
|                      |                          |                         | vs paid API latency      |
+----------------------+--------------------------+-------------------------+--------------------------+
| Guardrail Framework  | LLM Guard + Presidio     | Guardrails AI           | 10x faster execution;    |
|                      |                          |                         | minimal memory overhead  |
+----------------------+--------------------------+-------------------------+--------------------------+
| Citation Check       | DeBERTa-v3 NLI           | LLM-as-a-judge          | Deterministic scoring;   |
|                      |                          |                         | avoids recursive tokens  |
+----------------------+--------------------------+-------------------------+--------------------------+
| Hosting Runtime      | FastAPI + Docker (HF)    | Cloudflare Workers      | Native support for local |
|                      |                          |                         | Python ML/ONNX models    |
+----------------------+--------------------------+-------------------------+--------------------------+
```

---

## 4. Hardware & Runtime Resource Budget

```
+-----------------------------------------------------------------------------------+
|                        RUNTIME RESOURCE FOOTPRINT BUDGET                          |
+-----------------------------------------------------------------------------------+

   Total Target RAM (Cloud-Inference Container): < 2.0 GB (~1.40 GB)
   Total Target RAM (Full Offline Local Mode with Ollama `Meridian-3B-QLoRA`): ~3.7 GB (fits 8GB/16GB laptops & HF Spaces 16GB free tier)

   +-----------------------------------------------+-------------------+
   | Process Component                             | RAM Allocated     |
   +-----------------------------------------------+-------------------+
   | FastEmbed ONNX Runtime (bge-small)            | ~150 MB           |
   | FlashRank Cross-Encoder (TinyBERT)            | ~50 MB            |
   | DeBERTa-v3-small NLI (ONNX int8)              | ~250 MB           |
   | Microsoft Presidio Analyzer Engine            | ~200 MB           |
   | ChromaDB PersistentClient + Semantic Cache    | ~250 MB           |
   | FastAPI Application & LangGraph State         | ~200 MB           |
   | OS Kernel & Python Base Overhead              | ~300 MB           |
   +-----------------------------------------------+-------------------+
   | SUBTOTAL (CLOUD-INFERENCE CONTAINER)          | ~1.40 GB / 2.0 GB |
   +-----------------------------------------------+-------------------+
   | Optional Local Ollama (`Meridian-3B` Q4_K_M)  | +2.30 GB          |
   +-----------------------------------------------+-------------------+
   | TOTAL (100% OFFLINE LOCAL PRIVACY MODE)       | ~3.70 GB / 16 GB  |
   +-----------------------------------------------+-------------------+
```
