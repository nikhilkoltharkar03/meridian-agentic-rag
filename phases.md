# 🗺️ Project Phases & Implementation Roadmap (`phases.md`)

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails (**Meridian RAG**)  
**Author:** Nikhil Koltharkar  
**Repository:** `https://github.com/nikhilkoltharkar03/meridian-agentic-rag`  
**Last Updated:** 2026-12-26 (After Phase 8 Completion)  

> **How to use this document:** This is our living project tracker. It maps every phase from initial specifications to cloud deployment, shows exactly what has been built and verified (with commit hashes and test counts), and lists every remaining deliverable so progress is transparent for you, your mentor, and placement reviewers.

---

## 📊 Executive Progress Dashboard

```text
Overall Progress: [███████████████████████░░░]  9 / 10 Phases Complete (90%)
Backend Core:     [██████████████████████████]  100% Complete (Phases 1–6)
Eval & CI/CD:     [██████████████████████████]  100% Complete (Phase 7)
Local Model Pkg:  [██████████████████████████]  100% Code Ready (Phase 8 — Colab run optional)
UI & Deployment:  [░░░░░░░░░░░░░░░░░░░░░░░░░░]  0% Complete   (Phase 9)
```

| Metric | Current Verified Status |
| :--- | :--- |
| **Completed Phases** | Phase 0 through Phase 8 (9 phases) |
| **Remaining Phases** | Phase 9 (Next.js 16 Warm Editorial Frontend, OTEL & \$0 Cloud Deploy) |
| **Atomic Git Commits** | `28` Conventional Commits *(Phase 8 commits awaiting push)* |
| **Automated Test Suite** | **76 / 76 passing** (`pytest tests/ -v`, 0 warnings) |
| **50-Pair Eval Baseline** | `100%` Injection Block · `0` PII Leaks · `100%` HITL Rate · `93.24%` Citation Recall · `136.38 ms` p95 |
| **Code Quality (`ruff`)** | **100% passing** (`ruff check` + `ruff format --check` across `src/`, `scripts/`, `tests/`) |
| **Runtime Cost So Far** | **\$0.00** (100% offline-resilient sandbox + local ONNX + free-tier architecture) |

---

## 🧭 Master Phase Map

| Phase | Title | Status | Commits | Tests Added | Plain-English Summary |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **Phase 0** | Architecture, Specs, UI Direction & Repo Setup | ✅ **Done** | 2 | — | Wrote all blueprints, Civil Engineering mentor guide, Warm Editorial UI spec, and initialized Git. |
| **Phase 1** | Core Config & Validated Sandbox Fixtures | ✅ **Done** | 3 | 11 | Built central settings panel, 16 realistic mock Jira/Gmail/Notion records (incl. poisoned `GMAIL-999`), and `decisions.md`. |
| **Phase 2** | Hybrid Retrieval, Reranking & Semantic Cache | ✅ **Done** | 4 | 12 | Built dense + keyword search, RRF fusion, FlashRank reranker, zero-LLM CRAG scoring, and instant semantic cache. |
| **Phase 3** | Defense-in-Depth Guardrails (3 Layers) | ✅ **Done** | 4 | 24 | Built PII redaction, direct/indirect prompt injection shields, sentence-level NLI citation verifier, and HITL payload builder. |
| **Phase 4** | MCP v2 Connectors & Sandbox Client Layer | ✅ **Done** | 3 | 8 | Built official MCP Python SDK v2 server (8 tools with read/write annotations) + timeout-enforced parallel client. |
| **Phase 5** | LangGraph Orchestration DAG & 4-Tier LLM Failover | ✅ **Done** | 3 | 10 | Wired the 10-node workflow graph with CRAG self-correction, HITL `interrupt()`/`resume`, and Groq → Gemini → OpenRouter → Local SLM failover. |
| **Phase 6** | FastAPI Gateway & MCP v2 Streamable HTTP Mount | ✅ **Done** | 2 | 5 | Built production REST + SSE streaming API, HITL approval webhook, guardrails playground endpoint, and `/mcp` mount. |
| **Phase 7** | 50-Pair Golden Dataset, Promptfoo & Tiered CI/CD | ✅ **Done** | 3 | 3 | Curated 50-case quality exam, offline+Ragas eval runner (`100%` block, `0` leaks, `136ms` p95), Promptfoo config, and GitHub Actions gate. |
| **Phase 8** | Custom Local SLM (`Meridian-3B-QLoRA`) | ✅ **Done** | 3 | 3 | Built 1,650-pair disjoint synthetic dataset generator, Colab T4 Unsloth QLoRA notebook, Ollama `Modelfile`, and ablation protocol. |
| **Phase 9** | Next.js 16 Warm Editorial Frontend & \$0 Deployment | ⏳ **Next** | — | Planned | Build the Next.js 16 + Tailwind v4 UI with 3D orb/vector cloud, Dockerize backend for HF Spaces (16 GB RAM), deploy UI on Vercel + Neon Postgres. |

---

## ✅ Completed Phases (Detailed Breakdown)

### Phase 0 — Architecture, Specifications & Repository Initialization
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `a4a282e` `chore(repo): initialize git repository and add .gitignore`
  - `9e34839` `docs(specs): add PRD, architecture, API contract, UI design, and engineering specs`
- **Deliverables:**
  - [`.gitignore`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.gitignore) — Protects `.env`, `credentials/`, `.venv/`, `data/chroma_db/`, `*.sqlite*`, `*.gguf`, `frontend/node_modules/`.
  - [`prd.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/prd.md), [`architecture.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/architecture.md), [`tech-stack.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tech-stack.md), [`api-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/api-spec.md), [`design.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/design.md) (v6.0 Warm Editorial Light + 3D/Motion), [`rules.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/rules.md), [`SETUP.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/SETUP.md).
  - [`mentor-project-presentation.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/mentor-project-presentation.md) — Civil Engineering analogies & viva prep.
  - [`docs/eval-dataset-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/eval-dataset-spec.md), [`docs/fine-tuning-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/fine-tuning-spec.md), [`docs/interview-cheat-sheet.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/interview-cheat-sheet.md).

---

### Phase 1 — Project Configuration, Typed Settings & Sandbox Fixtures
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `5604237` `chore(config): add pyproject.toml, .env.example, and typed pydantic-settings config`
  - `3368a4b` `feat(fixtures): add schema-validated sandbox fixtures for Gmail, Notion, and Jira`
  - `d71116b` `docs(decisions): add plain-English and technical project decision log`
- **Key Modules Built:**
  - [`pyproject.toml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/pyproject.toml), [`uv.lock`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/uv.lock), [`.env.example`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.env.example)
  - [`src/config.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/config.py) — Singleton `pydantic-settings` configuration with threshold validators.
  - [`src/mcp/schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/schemas.py) + 16 deterministic fixtures in `data/mock_fixtures/` (6 Jira issues incl. `JIRA-1042`/`JIRA-1048`, 5 Gmail threads incl. PII `GMAIL-895` and indirect-injection `GMAIL-999`, 5 Notion pages incl. `NOTION-08` `$18,500/month`).
  - [`decisions.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/decisions.md) — Living plain-English + technical ADR log.
- **Verification:** `11` tests passing ([`tests/test_config.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_config.py), [`tests/test_fixtures.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_fixtures.py)).

---

### Phase 2 — Hybrid Retrieval Engine, Reranking & Semantic Cache
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `9aa9c4a` `feat(retrieval): implement hybrid BM25 + dense RRF fusion and FlashRank reranker`
  - `78f7052` `feat(retrieval): add ChromaDB persistent hybrid retriever and seed script`
  - `795a7f1` `feat(cache): add ChromaDB + FastEmbed semantic response cache`
  - `e992017` `docs(decisions): record Phase 2 retrieval and semantic cache modules`
- **Key Modules Built:**
  - [`src/retrieval/embeddings.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/embeddings.py) (`FastEmbedProvider` `BAAI/bge-small-en-v1.5`), [`src/retrieval/fusion.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/fusion.py) (`BM25Index`, `reciprocal_rank_fusion(k=60)`, `compute_crag_relevance`), [`src/retrieval/reranker.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/reranker.py) (`FlashRankReranker`).
  - [`src/retrieval/vector_store.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/vector_store.py) (`ChromaVectorStore` v1.5.9), [`src/retrieval/hybrid.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/hybrid.py) (`HybridRetriever`), [`src/retrieval/seed_index.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/seed_index.py).
  - [`src/retrieval/semantic_cache.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/semantic_cache.py) (`SemanticCache` with `cosine >= 0.96`, scope isolation, chunk-staleness invalidation).
- **Verification:** `12` tests passing ([`tests/test_fusion.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_fusion.py), [`tests/test_hybrid_retriever.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_hybrid_retriever.py), [`tests/test_semantic_cache.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_semantic_cache.py)).
- **Operational Note:** Run `uv run python -m src.retrieval.seed_index` once with internet access to download ONNX weights and populate `./data/chroma_db`.

---

### Phase 3 — Defense-in-Depth Guardrails (Input, Context & Output Layers)
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `f46ed63` `feat(guardrails): add PII redactor with Presidio and regex fallback`
  - `de0a1a6` `feat(guardrails): add direct and indirect prompt injection scanner`
  - `09683ab` `feat(guardrails): add sentence-level NLI citation verifier and HITL payload helper`
  - `aec7a81` `docs(decisions): record Phase 3 defense-in-depth guardrail modules`
- **Key Modules Built:**
  - [`src/guardrails/pii.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/pii.py) (`PIIRedactor` w/ Luhn card check & protected ticket-ID allowlist).
  - [`src/guardrails/injection.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/injection.py) (`PromptInjectionScanner`, `InputGuardrail`, `sanitize_retrieved_context()` blocking `GMAIL-999`).
  - [`src/guardrails/nli_verifier.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/nli_verifier.py) (`DebertaNLIScorer`, `TokenOverlapNLIScorer`, `OutputCitationVerifier`, `build_hitl_approval_payload()`).
- **Verification:** `24` tests passing ([`tests/test_guardrails_pii.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_pii.py), [`tests/test_guardrails_injection.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_injection.py), [`tests/test_guardrails_nli.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_nli.py)).

---

### Phase 4 — MCP Python SDK v2 Connectors & Sandbox Client Layer
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `f44cda7` `feat(mcp): add sandbox workspace store and MCP v2 server with 8 tools`
  - `23e2363` `feat(mcp): add MCP v2 client manager with timeout enforcement and chunk fan-out`
  - `abc3205` `docs(decisions): record Phase 4 MCP v2 server and client layer`
- **Key Modules Built:**
  - [`src/mcp/sandbox_store.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/sandbox_store.py) (`SandboxWorkspaceStore` w/ simplified JQL parsing, in-memory mutation diffs, `reset()`).
  - [`src/mcp/server.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/server.py) (`create_mcp_server()` on `mcp==2.3.0`, 6 read-only tools + 2 destructive tools with `ToolAnnotations`, live `httpx` Jira/Notion adapters).
  - [`src/mcp/client.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/client.py) (`MCPClientManager` on `mcp.client.Client`, `asyncio.wait_for` timeouts, `fetch_as_chunks()` parallel fan-out).
- **Verification:** `8` tests passing ([`tests/test_mcp_server.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_mcp_server.py), [`tests/test_mcp_client.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_mcp_client.py)).

---

### Phase 5 — LangGraph Orchestration DAG & 4-Tier LLM Failover
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `25b0f47` `feat(agents): add LangGraph state schemas and 4-tier LLM failover router`
  - `73e57f0` `feat(agents): add LangGraph DAG with CRAG cycle, guardrails, cache, and HITL interrupt`
  - `6874ba4` `docs(decisions): record Phase 5 LangGraph DAG and 4-tier LLM router`
- **Key Modules Built:**
  - [`src/agents/state.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/state.py) (`AgentState`, `ProposedAction`, `CitationItem`, `RouteDecision`).
  - [`src/agents/llm_router.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/llm_router.py) (Rule-first routing + `FourTierLLMRouter`: Groq → Gemini → OpenRouter → Ollama `meridian-3b-qlora` + offline extractive fallback).
  - [`src/agents/checkpointer.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/checkpointer.py) (`InMemorySaver` & `AsyncSqliteSaver`).
  - [`src/agents/graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/graph.py) (10-node LangGraph v1.3.3 DAG: input guardrails → semantic cache → adaptive router → retrieval + context sanitizer → bounded CRAG rewrite → HITL `interrupt()`/`Command(resume=...)` → synthesis → output NLI verifier → cache store).
- **Verification:** `10` tests passing ([`tests/test_llm_router.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_llm_router.py), [`tests/test_agent_graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_agent_graph.py)).

---

### Phase 6 — FastAPI Gateway, SSE Streaming & MCP v2 Streamable HTTP Mount
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `d5410d0` `feat(api): add FastAPI gateway with REST, SSE streaming, HITL approval, and MCP mount`
  - `b2ad827` `docs(decisions): record Phase 6 FastAPI gateway and MCP HTTP mount`
- **Key Modules Built:**
  - [`src/api_schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/api_schemas.py) — Request/response schemas matching [`api-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/api-spec.md).
  - [`src/main.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/main.py) — FastAPI app factory mounting `/mcp` inside ASGI lifespan (`mcp.session_manager.run()`), CORS `expose_headers=["Mcp-Session-Id"]`, environment-gated Bearer auth, and 7 REST/SSE endpoints (`/health`, `/query`, `/query/stream`, `/agent/approval`, `/agent/state/{thread_id}`, `/guardrails/inspect`, `/mcp/tools`).
- **Verification:** `5` tests passing ([`tests/test_api.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_api.py)).

---

### Phase 7 — Golden Evaluation Dataset, Promptfoo Red-Team & Tiered CI/CD
- **Status:** ✅ Complete & Pushed to GitHub
- **Commits:**
  - `3f36dda` `feat(eval): add 50-pair golden dataset and offline/Ragas eval runner`
  - `51a89d0` `ci(eval): add Promptfoo red-team config and tiered GitHub Actions gate`
  - `551314e` `docs(tracking): mark Phase 7 complete in phases.md and decisions.md`
- **Key Deliverables Completed:**
  - [x] [`data/eval_dataset.json`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/data/eval_dataset.json) — 50 curated `SingleTurnSample` Q&A pairs (`15` single-hop, `20` multi-hop, `10` CRAG abstention, `5` adversarial; `10` stratified `fast` smoke cases).
  - [x] [`tests/eval_runner.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/eval_runner.py) — Offline + optional `--live-llm` / `--use-ragas` evaluation harness with JSON report export.
  - [x] [`promptfooconfig.yaml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/promptfooconfig.yaml) — Promptfoo `^0.105` config targeting `indirect-prompt-injection`, `pii:direct`, `context-faithfulness`, and `context-recall`.
  - [x] [`.github/workflows/eval.yml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.github/workflows/eval.yml) — Automated GitHub Actions workflow (`ruff` + `pytest` + `fast-eval` on PRs; manual `full-eval`).
  - [x] [`tests/test_eval_dataset.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_eval_dataset.py) — Schema, fixture-grounding, and smoke-gate tests (`3` passed).
- **Verified 50-Pair Offline Baseline:** `injection_block_rate=1.0`, `pii_leak_count=0`, `hitl_interrupt_rate=1.0`, `avg_citation_recall=0.9324`, `latency_p95_ms=136.38ms`, `gates_passed=true`.

---

### Phase 8 — Custom Fine-Tuned Local SLM (`Meridian-3B-QLoRA`)
- **Status:** ✅ Complete Locally *(Code & Notebook Ready — run Colab notebook once on free T4 to export weights)*
- **Key Deliverables Completed:**
  - [x] [`scripts/generate_finetune_dataset.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/scripts/generate_finetune_dataset.py) — Generates deterministic `1,500` train + `150` val ChatML JSONL splits (`900/300/300` synthesis/abstention/rewrite), strictly disjoint from `data/eval_dataset.json`.
  - [x] [`notebooks/train_meridian_3b_qlora.ipynb`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/notebooks/train_meridian_3b_qlora.ipynb) — Free Google Colab T4 Unsloth + TRL QLoRA notebook exporting `GGUF Q4_K_M` (~1.9 GB) with optional Hugging Face Hub push.
  - [x] [`Modelfile`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/Modelfile) — Local Ollama packaging recipe (`num_ctx 4096`, `temperature 0.0`).
  - [x] [`docs/ablation-benchmarks.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/ablation-benchmarks.md) — 3-model ablation table & reproducible commands.
  - [x] [`tests/test_finetune_dataset.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_finetune_dataset.py) — Integrity, disjointness, `Modelfile`, and notebook tests (`3` passed).
- **Optional User Step:** Run [`notebooks/train_meridian_3b_qlora.ipynb`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/notebooks/train_meridian_3b_qlora.ipynb) on Google Colab T4 (~40 min, \$0) to produce your `meridian-3b-qlora-Q4_K_M.gguf` weights for Ollama.

---

## ⏳ Remaining Phases (Detailed Execution Plan)

### Phase 9 — Next.js 16 Warm Editorial Frontend, Observability & \$0 Cloud Deployment *(Up Next)*
- **Goal:** Build the recruiter-ready **Warm Editorial Light** web application (`design.md` v6.0), wire live SSE streaming + HITL approvals, seed real embeddings, and deploy the full stack for **\$0/month**.
- **Planned Deliverables:**
  - [ ] `frontend/` — **Next.js 16** (App Router, React 19.2, Turbopack, `proxy.ts`) + **Tailwind CSS v4** (`@theme inline`) + `shadcn/ui` + `motion/react`:
    - **Warm Editorial Light Palette:** `#FAF9F6` warm alabaster canvas, `#F3F1EC` parchment sidebar, `#FFFFFF` crisp paper surfaces, `#1C1917` charcoal ink, `#C2410C` terracotta accent, `#FEF08A` yellow marker citation sweep (`Newsreader` + `Geist` + `Geist Mono`).
    - **4 Purposeful 3D & Motion Elements:**
      1. Tactile micro-interactions (highlighter pen sweep on citations, spring slide-over Citation Sheet, shimmer reasoning line, rolling KPI counters).
      2. Interactive 3D ambient orb on empty home screen (respects `prefers-reduced-motion`).
      3. Animated SVG data-flow beams on `Connectors` tab.
      4. Draggable 3D embedding space cloud on `Connectors` tab.
    - **4 Clean Views:** `Chat` (live SSE stream + inline HITL Approval Card + Citation Sheet), `Connectors` (live `/api/v1/mcp/tools` + vector explorer), `Guardrails` (live `/api/v1/guardrails/inspect` bench), and `Evaluations` (Ragas + 3-model ablation dashboard).
  - [ ] `src/observability/tracing.py` — LangSmith + OpenTelemetry (`LANGSMITH_OTEL_ENABLED=true`) trace helper.
  - [ ] `Dockerfile` + `docker-compose.yml` — Backend container tuned for **Hugging Face Spaces Docker CPU Basic (16 GB RAM free)** (~1.4 GB footprint).
  - [ ] Production Postgres checkpointer (`langgraph-checkpoint-postgres` + **Neon Serverless Postgres** auto-wake).
  - [ ] `README.md` — Polished portfolio homepage with architecture diagram, live demo links, ablation table, and automated CI quality badges.
  - [ ] Run `uv run python -m src.retrieval.seed_index` online to populate real `FastEmbed` vectors in `./data/chroma_db`.
  - [ ] Deploy Frontend → **Vercel**, Backend → **Hugging Face Spaces**, Checkpoint DB → **Neon Postgres**, Model Weights → **Hugging Face Hub**.
  - [ ] Update `decisions.md` and `phases.md`.

---

## 🔗 How the Phases Connect End-to-End

```text
Phase 1 (Config & Fixtures)
   │
   ├──► Phase 2 (ChromaDB + BM25 + RRF + FlashRank + Semantic Cache)
   ├──► Phase 3 (Presidio PII + Injection Shield + DeBERTa NLI + HITL Payload)
   └──► Phase 4 (MCP Python SDK v2 Server & Timeout-Enforced Client)
          │
          ▼
Phase 5 (LangGraph 10-Node DAG + 4-Tier Failover + HITL interrupt/resume)
          │
          ▼
Phase 6 (FastAPI Gateway: REST + SSE + Approval Webhook + /mcp HTTP Mount)
          │
          ├──► Phase 7 (50-Pair Golden Eval + Promptfoo Red-Team + GitHub CI Gates)
          ├──► Phase 8 (Custom Meridian-3B-QLoRA Local Model via Colab + Ollama)
          └──► Phase 9 (Next.js 16 Warm Editorial UI + HF Spaces / Vercel / Neon Deploy)
```

---

## 📝 Living Tracker Policy
At the end of every phase (7, 8, and 9), we will update both **`phases.md`** (marking deliverables, commits, and test counts) and **`decisions.md`** (recording plain-English + technical rationale) before moving to the next milestone.
