# 🎯 Technical Interview & Viva Defense Cheat Sheet

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Candidate:** Nikhil Koltharkar  

Use these concise, high-impact engineering answers during **Placement Technical Interviews** and **Final Year Project Viva Reviews**.

---

## 🧠 1. Retrieval & Ranking Architecture

### Q1: "Why did you use Hybrid Search (Dense + BM25) instead of just Vector Embeddings?"
> **Answer:** *"Dense vector embeddings (`BAAI/bge-small-en-v1.5`) are great at capturing semantic meaning, but they often fail on exact alphanumeric identifiers like Jira ticket IDs (`JIRA-1042`), error codes (`ERR_LOCK_042`), or employee names. By combining **Dense Cosine Search** in ChromaDB with **Sparse Keyword Search (`BM25Okapi`)** using **Reciprocal Rank Fusion (RRF)**:*
> $$\text{RRF\_Score}(d) = \frac{1}{60 + \text{rank}_{\text{dense}}(d)} + \frac{1}{60 + \text{rank}_{\text{sparse}}(d)}$$
> *we get both semantic understanding and exact keyword precision without needing to tune fragile linear weights."*

### Q2: "Why add FlashRank Reranking after Hybrid Search?"
> **Answer:** *"Bi-encoder embeddings compress an entire paragraph into a single 384-dimensional vector, which loses fine-grained token interactions between the query and the document. Our pipeline retrieves the Top-50 candidates via fast RRF, and then runs **`FlashRank` (`ms-marco-TinyBERT-L-2-v2`)**, a 4MB quantized Cross-Encoder that performs full pairwise attention across the query and passage on CPU in **under 20 milliseconds**, filtering the Top 50 down to the 5 highest-precision chunks."*

---

## 🔄 2. Agentic Workflow & Self-Correction (LangGraph + CRAG)

### Q3: "What makes your RAG system 'Agentic' and 'Self-Correcting'?"
> **Answer:** *"In a naive RAG pipeline, if the vector search returns irrelevant documents, the LLM blindly synthesizes a hallucinated answer from bad context. In our **LangGraph** state machine, we implement **Corrective RAG (CRAG)**: after reranking, a dedicated **Relevance Grader Node** scores the retrieved chunks. If the relevance score is below `0.70`, the graph takes a conditional cycle edge to a **Query Reformulator Node** that rewrites the search terms and re-queries the index before synthesis."*

### Q4: "Why did you choose LangGraph over CrewAI or AutoGen?"
> **Answer:** *"CrewAI and AutoGen rely heavily on unconstrained conversational loops between agents, which are unpredictable in latency and token cost. **LangGraph (`v1.0.8+`)** lets us model our agent as a **strictly typed, deterministic State Machine** with explicit cycle limits, async SQLite/Postgres checkpointing, and native **`interrupt()` / `Command(resume=...)`** primitives for Human-in-the-Loop safety."*

### Q5: "How does your Task-Aware Multi-Model Routing work?"
> **Answer:** *"Not every graph node requires a massive 70B or Pro model. We route lightweight control nodes—like the **Adaptive Query Router** and **CRAG Relevance Grader**—to **`Google Gemini 3.5 Flash-Lite`**, which executes in under 150ms and has a high free-tier daily quota. For heavy multi-hop synthesis, we use **`Groq Llama 3.3 70B`** (~476 tokens/sec) with an automatic 3-tier `with_fallbacks` cascade to **`Gemini 3.8 Flash`**, **`Gemini 2.5 Pro`**, and **`Gemini 3.5 Flash-Lite`** so the system never fails on `429 Rate Limit` errors."*

---

## 🛡️ 3. 3-Layer Guardrails & Zero-Hallucination Math

### Q6: "How do you mathematically verify citations without calling another slow LLM?"
> **Answer:** *"Calling an LLM-as-a-judge on every live user response doubles latency and token cost. Instead, our Output Guardrail runs a quantized **ONNX `DeBERTa-v3-small` Natural Language Inference (NLI) Cross-Encoder** locally on CPU in ~15ms per sentence. It treats the cited source chunk as the **Premise** and the generated sentence as the **Hypothesis**, outputting probabilities for `[Entailment, Neutral, Contradiction]`. Any claim with an Entailment probability below **95%** is automatically stripped or re-prompted."*

### Q7: "How does your Human-in-the-Loop (HITL) approval mechanism work under the hood?"
> **Answer:** *"Read-only tools (`jira_search`, `gmail_search`) execute automatically. However, state-mutating tools (`jira_transition_issue`, `gmail_send_draft`) invoke LangGraph's **`interrupt()`** primitive. This serializes the current graph state to **`AsyncSqliteSaver` / `AsyncPostgresSaver`**, halts execution without blocking the FastAPI worker thread, and sends an approval card to the UI. Only when the supervisor clicks **Approve** (which sends `Command(resume={'status': 'APPROVED'})` with the same `thread_id`) does the tool execute."*

### Q8: "How do you prevent PII leaks and Prompt Injections (both Direct & Indirect)?"
> **Answer:** *"We defend against both direct user attacks and **Indirect Prompt Injections** (malicious instructions hidden inside an incoming Gmail email or Jira ticket fetched by MCP):*
> 1. ***LLM Guard*** *scans raw prompts and retrieved context for jailbreaks, system-prompt extraction, and instruction-override attacks in <35ms.*
> 2. ***Microsoft Presidio*** *uses NLP NER + regex recognizers to replace emails, phone numbers, credit cards, and API keys with placeholder tokens (`<EMAIL_ADDRESS>`, `<PHONE_NUMBER>`).*
> 3. ***Promptfoo Red-Teaming*** *runs automated `indirect-prompt-injection`, `pii:direct`, and `rbac` probes in CI/CD on every PR."*

---

## 🔌 4. Model Context Protocol (MCP) & CI/CD Evaluation

### Q9: "What is MCP (Model Context Protocol) and why did you use it?"
> **Answer:** *"MCP is the open industry standard (originally introduced by Anthropic) that standardizes how AI agents discover and invoke external tools over JSON-RPC 2.0 (`tools/list`, `tools/call`). Using the official Python **MCP SDK v2 (`from mcp.server import MCPServer`)** over **Streamable HTTP** (mounted cleanly in FastAPI with lifespan-managed `mcp.session_manager.run()` and `TransportSecuritySettings`), our Gmail, Notion, and Jira connectors are completely decoupled from the LangGraph orchestrator—meaning any MCP-compliant client can plug into them."*

### Q10: "How do you test this system in CI/CD without flaky external APIs?"
> **Answer:** *"We engineered a **Deterministic Sandbox Mode (`MCP_SANDBOX_MODE=true`)** backed by schema-validated JSON fixtures in `data/mock_fixtures/`. On every Pull Request, GitHub Actions runs **tiered evaluation**: 100% of deterministic local checks (Presidio, LLM Guard, RRF Recall@5, DeBERTa NLI — 0 API calls) plus a 10-pair Ragas smoke test, while the full 50-pair cross-provider benchmark runs pre-release."*

---

## ⚡ 5. Cost Engineering & Custom Fine-Tuning (`Meridian-3B-QLoRA`)

### Q11: "How do you prevent free-tier API quota exhaustion in an Agentic RAG pipeline?"
> **Answer:** *"Naive Agentic RAG burns 6–7 LLM calls per query. We cut that down to **1 LLM call per query** using three techniques:*
> 1. *Replaced LLM CRAG document grading with our local **`FlashRank` cross-encoder score** (`<20ms`, 0 API calls) and deterministic rule-first routing for `@source` / ticket IDs.*
> 2. *Added a **ChromaDB + FastEmbed Semantic Cache** (`cosine >= 0.96`) returning repeat queries in `<80ms` with 0 API calls.*
> 3. *Built a **4-Tier Hybrid Failover Cascade**: Groq (`70B` + high-RPD `8B Instant`) $\rightarrow$ Google Gemini $\rightarrow$ OpenRouter (`openrouter/free`) $\rightarrow$ our custom local **`Meridian-3B-QLoRA`** via Ollama."*

### Q12: "Why did you fine-tune a custom 3B QLoRA model instead of pre-training from scratch?"
> **Answer:** *"Pre-training a base LLM from scratch takes millions of dollars in compute. Instead, we used **Unsloth + TRL QLoRA** for free on a Google Colab T4 GPU to fine-tune **`Qwen2.5-3B-Instruct`** on 1,500 citation-grounded RAG synthesis and safe-abstention examples, then quantized it to **GGUF `Q4_K_M` (~1.9 GB)** for local Ollama serving. That gives us unlimited \$0 offline inference and lets us publish a real 3-way ablation benchmark on our 50-pair Ragas suite: **Untuned Base 3B vs. Custom `Meridian-3B-QLoRA` vs. Cloud Groq 70B**."*
