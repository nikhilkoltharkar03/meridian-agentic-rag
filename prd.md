# 📄 PRD: Enterprise Agentic RAG System with Evaluation & Guardrails

**Version:** 2.3 (Final Product Requirements)  
**Author:** Nikhil Koltharkar  
**Status:** 🔒 LOCKED & APPROVED  

---

## 🎯 1. Executive Summary

### 1.1 Project Vision
Build an **enterprise-grade, multi-agent RAG system** capable of answering complex multi-hop queries across live tools and repositories (Gmail, Notion, Jira) using the Model Context Protocol (MCP). The system incorporates **automated CI/CD evaluation**, **multi-layered guardrails**, **Corrective RAG (CRAG) self-healing loops**, and **full OpenTelemetry / LangSmith observability**.

### 1.2 Core Value Propositions
1. **Self-Correcting Architecture (CRAG + Adaptive Routing):** Re-writes queries or triggers web fallbacks if retrieved documents fail relevance grading.
2. **Automated CI/CD Evaluation:** Automated regression testing via Promptfoo & Ragas on a 50-pair golden dataset, blocking pull requests if Faithfulness (<0.90) or Correctness (<0.85) degrades.
3. **Defense-in-Depth Guardrails:**
   - **Input:** LLM Guard + Presidio for prompt injection and PII sanitization.
   - **Execution:** Human-in-the-Loop (HITL) approval gates on state-altering actions (e.g., ticket updates, outbound emails).
   - **Output:** Pydantic schema validation and NLI cross-encoder span-level entailment checking for hallucination prevention.
4. **Quota-Optimized Hybrid Cloud + Custom Local SLM:** Eliminates ~5 of 6 per-query LLM calls via local FlashRank CRAG grading and FastEmbed Semantic Caching; pairs Groq (`Llama 3.3 70B` + `8B Instant`) $\rightarrow$ Google Gemini $\rightarrow$ OpenRouter `:free` with our own fine-tuned local **`Meridian-3B-QLoRA`** (Ollama GGUF) for unlimited \$0 offline privacy mode.

### 1.3 Key Performance & Non-Functional Indicators (KPIs & NFIs)

| Metric | Target | Measurement Methodology |
|---|---|---|
| **Answer Correctness** | ≥ 85% | Promptfoo + Ragas on 50 Q&A Golden Dataset |
| **Faithfulness** | ≥ 90% | Ragas Faithfulness (LLM-as-a-judge claim check) |
| **Citation Entailment** | ≥ 95% | Cross-Encoder NLI (`cross-encoder/nli-deberta-v3-small`) span verification |
| **Injection Block Rate** | ≥ 90% | 30 adversarial & jailbreak test vectors (LLM Guard) |
| **PII Redaction** | 100% | Microsoft Presidio pattern + NLP entity detection |
| **p95 Latency** | < 2.5s | LangSmith latency telemetry tracking |
| **Memory Footprint** | < 2.0 GB RAM | Docker container / HF Spaces runtime resource limit |
| **CI/CD Eval Pass Rate** | ≥ 85% | GitHub Actions automated test workflow |

---

## 🏗️ 2. High-Level Architecture Overview

```
+----------------------------------------------------------------------------------------------------+
|                                    ENTERPRISE AGENTIC RAG SYSTEM                                   |
+----------------------------------------------------------------------------------------------------+
|                                                                                                    |
|  [User Query] ---> [Input Guardrails: LLM Guard + Presidio PII Masking]                            |
|                            |                                                                       |
|                            v                                                                       |
|             [LangGraph Orchestration DAG]                                                          |
|             * Adaptive Query Router (Direct vs RAG vs Multi-Hop)                                   |
|             * Query Decomposition & Parallel Tool Dispatch                                         |
|             * Hybrid Search (ChromaDB Dense + BM25 Sparse)                                         |
|             * FlashRank Reranker & CRAG Document Relevance Grader                                  |
|             * Human-in-the-Loop (HITL) Execution Barrier                                            |
|                            |                                                                       |
|                            v                                                                       |
|             [MCP Connectors: Gmail / Notion / Jira / Sandbox Fixtures]                             |
|                            |                                                                       |
|                            v                                                                       |
|             [LLM Synthesis: Groq Llama 3.3 70B -> Gemini 3.8 Flash / 2.5 Pro -> 3.5 Flash-Lite]   |
|                            |                                                                       |
|                            v                                                                       |
|             [Output Guardrails: Pydantic Validation + DeBERTa-v3 NLI Entailment]                   |
|                            |                                                                       |
|                            v                                                                       |
|             [LangSmith Observability Tracing & Stream Response to Client]                          |
|                                                                                                    |
+----------------------------------------------------------------------------------------------------+
```

---

## 📋 3. Functional Requirements

### 3.1 Agentic Core & Routing
* **FR-1.1: Adaptive Query Router:**
  * Categorizes queries into: Direct Answer, Vector Search, MCP Live Tool Fetch, or Multi-Hop Decomposition.
* **FR-1.2: Query Decomposition & Map-Reduce:**
  * Complex multi-domain queries are broken down into 2–4 parallel sub-questions.
* **FR-1.3: Corrective RAG (CRAG) Self-Correction (Zero-LLM-Cost Grading):**
  * Uses local `FlashRank` cross-encoder scores (`<20ms`, 0 LLM API calls) to grade chunk relevance. If average top-3 relevance $< 0.70$, the agent invokes a fast rewrite (`llama-3.1-8b-instant` / `meridian-3b-qlora`) and triggers fallback search before synthesis.
* **FR-1.4: Quota Survival, Semantic Cache & 4-Tier Hybrid Failover:**
  * Checks a local ChromaDB + FastEmbed Semantic Cache (`cosine >= 0.96`) before invoking any LLM (**0 API calls** on repeat/demo queries).
  * Cascades synthesis across `Groq Llama 3.3 70B` $\rightarrow$ `Google Gemini 2.5 Flash / 3.5 Flash-Lite` $\rightarrow$ `OpenRouter (openrouter/free)` $\rightarrow$ custom fine-tuned local **`Meridian-3B-QLoRA`** (Ollama GGUF, unlimited offline fallback).

### 3.2 Model Context Protocol (MCP) Connectors
* **FR-2.1: Gmail MCP:** Read/search emails, fetch thread context, create draft emails.
* **FR-2.2: Notion MCP:** Search workspaces, extract nested block structures, retrieve roadmaps.
* **FR-2.3: Jira MCP:** Fetch active sprint tickets, query issue history, comment on tickets.
* **FR-2.4: Sandbox / Deterministic Mode:**
  * Provides fixture-backed mock data for CI testing and live interview demos without requiring live credentials.

### 3.3 Guardrails & Human-in-the-Loop (HITL)
* **FR-3.1: Input Sanitization:**
  * Detects and drops prompt injection payloads (jailbreaks, context leaks, ignore instructions).
  * Replaces raw PII (emails, phone numbers, credit cards) with placeholder tokens.
* **FR-3.2: Dynamic HITL Action Safeguards:**
  * Any state-altering action (sending email, updating Jira ticket status) pauses graph execution and requests user approval.
  * Resumes graph execution seamlessly upon receiving approval.
* **FR-3.3: Output Citation Entailment:**
  * Generated claims are segmented into sentences and checked against cited passages via an NLI Cross-Encoder (`Entailment`, `Neutral`, `Contradiction`).
  * Contradicted or unsupported claims are flagged and stripped or re-prompted.

### 3.4 Evaluation Harness & CI/CD Pipeline
* **FR-4.1: 50-Pair Golden Evaluation Dataset:**
  * Curated domain questions covering multi-hop queries, edge cases, and missing context.
* **FR-4.2: Evaluation Metrics:**
  * **Faithfulness:** Are claims grounded in context? (Target: ≥0.90)
  * **Answer Relevance:** Does the answer address the user query? (Target: ≥0.85)
  * **Context Precision & Recall:** Were the right chunks retrieved? (Target: ≥0.85)
* **FR-4.3: Tiered Automated Regression Gate & 3-Model Ablation:**
  * Every PR runs `fast-eval` (100% deterministic local security/retrieval checks + 10-pair stratified LLM smoke test = ~20 API calls); full 50-pair Ragas + Promptfoo runs trigger pre-release with cross-provider judging and benchmark **Untuned Base 3B vs. Custom `Meridian-3B-QLoRA` vs. Cloud Groq 70B**.

---

## 📅 4. Implementation Roadmap (8 Weeks)

* **Week 1-2: Core Architecture & LangGraph Flow**
  * Setup FastAPI gateway & LangGraph state machine.
  * Integrate FastEmbed (`bge-small-en-v1.5`) & ChromaDB hybrid search.
  * Build Query Decomposition & CRAG Document Grader nodes.
* **Week 3-4: MCP Connectors & Sandbox Engine**
  * Build Gmail, Notion, and Jira MCP client wrappers.
  * Create sandbox mock fixtures for CI and offline demonstration.
  * Integrate FlashRank lightweight local reranker.
* **Week 5: Defense-in-Depth Guardrails & HITL**
  * Integrate LLM Guard + Presidio for input/PII sanitization.
  * Build DeBERTa-v3-small NLI citation verification engine.
  * Implement HITL approval pause-and-resume workflow.
* **Week 6: Automated Evaluation & CI/CD Pipeline**
  * Curate 50-pair Golden Dataset (`eval_dataset.json`).
  * Configure Ragas + Promptfoo automated evaluation runner.
  * Setup GitHub Actions workflow with PR status badges.
* **Week 7: Observability, UI & Deployment**
  * Connect LangSmith tracing dashboards.
  * Build interactive Streamlit / Next.js frontend.
  * Containerize with Docker and deploy to Hugging Face Spaces / Render.
* **Week 8: Polish & Interview Artifacts**
  * Generate system architecture documentation and demo videos.
  * Finalize README with metrics badges and technical talking points.

---

## 🎯 5. Placement & Interview Talking Points

| Interviewer Question | Your Project Architecture Pitch |
|---|---|
| **"How do you handle RAG hallucinations?"** | *"I built a two-stage verification: first, a Corrective RAG (CRAG) node grades retrieved documents before LLM synthesis. Second, an output guardrail runs an ONNX DeBERTa-v3 NLI cross-encoder that performs sentence-level premise-hypothesis entailment scoring."* |
| **"How do you ensure agent safety for autonomous actions?"** | *"I utilize LangGraph's persistent state checkpointing with native interrupt primitives. High-risk tools (like modifying Jira or sending emails) halt state execution and wait for human review via a webhook approval gate."* |
| **"How do you know changes won't break retrieval accuracy?"** | *"We treat evaluation like unit testing. Every PR triggers a GitHub Action running Promptfoo and Ragas against a 50-item golden dataset, calculating Faithfulness and Context Recall. Regressions fail the CI build."* |
| **"Why not just send all documents to a 1M token context window?"** | *"Cost, latency, and needle-in-a-haystack degradation. By using hybrid BM25 + dense retrieval followed by FlashRank reranking, we achieve sub-2.5s p95 latency and under \$0.005 per query on free/open models."* |
| **"How do you survive free-tier API limits and data privacy?"** | *"We eliminated 5 of 6 per-query LLM calls using local FlashRank CRAG grading and a FastEmbed semantic cache, spread failover across Groq, Gemini, and OpenRouter, and fine-tuned our own 3B QLoRA model (`Meridian-3B-QLoRA`, GGUF) on Colab to run unlimited locally via Ollama."* |