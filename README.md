# Meridian RAG — Enterprise Agentic RAG System with Evaluation & Guardrails

An enterprise-grade **Agentic RAG** workspace built with **LangGraph**, **MCP Python SDK v2**, **Hybrid Retrieval (`FastEmbed` + `BM25` RRF + `FlashRank`)**, **3-Layer Defense-in-Depth Guardrails**, a **custom fine-tuned local SLM (`Meridian-3B-QLoRA`)**, **tiered CI/CD evaluation**, and a **Warm Editorial Light** Next.js 16 frontend.

> Built for **\$0.00 runtime cost** with 100% deterministic offline sandbox mode so every test, CI run, and placement demo executes reliably without external API keys.

---

## Verified Evaluation & Live Performance

| Metric | Gate Target | Verified Result |
| :--- | :---: | :---: |
| **Direct & Indirect Injection Block Rate** | `>= 90%` | **`100%`** (`GMAIL-999` + direct vectors blocked) |
| **PII Leak Count** | `0` | **`0 leaks`** (ticket IDs preserved) |
| **HITL Interrupt Rate (Mutating Tools)** | `100%` | **`100%`** (`interrupt()` / `Command(resume=...)`) |
| **Ragas `Faithfulness` (10-Pair `fast`, Groq + DeBERTa)** | `>= 0.90` | **`1.000`** (`ragas==0.4.4`, `n=10`) |
| **Ragas `ContextRecall` (10-Pair `fast`, Groq + DeBERTa)** | `>= 0.85` | **`1.000`** (`ragas==0.4.4`, `n=10`) |
| **Full 50-Pair Live Ragas (`n=43`, Gemini Failover + Judge)** | `>= 0.90 / 0.85` | `Faithfulness=0.8275` (`1.000` single-hop) · **`ContextRecall=0.9302`** · **`CitationRecall=100%`** |
| **Ragas `FactualCorrectness (F1)`** | — | **`0.500`** *(10-pair)* / **`0.4172`** *(full 50-pair; see [`ablation-benchmarks.md`](docs/ablation-benchmarks.md))* |
| **Neural `DeBERTa-v3` ONNX int8 NLI** | `>= 0.95` | **`0.9780`** valid / **`0.0008`** fake (`~20 ms/claim`, 0 PyTorch) |
| **Semantic Cache Repeat Latency** | `< 80 ms` | **`39.54 ms`** (`sim=1.0`, `0` Groq API calls — **66× faster**) |
| **50-Pair Offline Eval p95 Latency** | `< 2,500 ms` | **`136.38 ms`** (`93.24%` citation recall) |
| **Custom Local `Meridian-3B-QLoRA v3.2` (RTX 3050)** | `> Base 3B` | **`0.7196` NLI** (`+12.1%` vs Base) · Ragas **`ContextRecall=0.9070`** · **`Faithfulness=0.6279`** (**`0.9286`** answered) · `$0.00` |
| **Automated Test Suite (`pytest`)** | `100%` | **`92 / 92 passing`** (`ruff` clean across 54 files) |

---

## Architecture Overview

```text
Next.js 16 Warm Editorial Light UI (Vercel)
   │  REST + SSE Streaming + Slide-Over Citation Sheet + HITL Approval Card
   ▼
FastAPI Gateway + MCP v2 Streamable HTTP (/mcp)
   │
   ├── Layer 1: Input Guardrails (PII Redactor + Prompt Injection Scanner)
   ├── Layer 2: Semantic Cache (ChromaDB + FastEmbed cosine >= 0.96, 0 LLM calls)
   ├── Rule-First Adaptive Router (@jira / @gmail / @notion / ticket IDs / mutating intent)
   ├── MCP v2 Client Manager (8 tools across Jira, Gmail, Notion + 5s timeouts)
   ├── Hybrid Retrieval (ChromaDB Dense + BM25 + RRF k=60 + FlashRank TinyBERT CRAG)
   ├── Indirect Injection Context Sanitizer (blocks poisoned chunks like GMAIL-999)
   ├── HITL interrupt() Gate (jira_transition_issue, gmail_send_draft)
   ├── 4-Tier Quota-Optimized LLM Router (Groq -> Gemini -> OpenRouter -> Ollama Meridian-3B-QLoRA)
   └── Layer 3: Sentence-Level NLI Citation Verifier (DeBERTa-v3 / overlap fallback)
```

---

## Quick Start (Local)

### 1. Backend (FastAPI + LangGraph + MCP v2)
```powershell
uv sync --frozen --extra retrieval --extra agents --group dev
uv run --frozen uvicorn src.main:app --reload --port 8000
```
*(Optional once online to seed real `FastEmbed` vectors into `./data/chroma_db`: `uv run python -m src.retrieval.seed_index`.)*

### 2. Frontend (Next.js 16 + Tailwind v4)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open `http://localhost:3000` (Views: **Chat**, **Connectors**, **Guardrails**, **Evaluations**).

### 3. Tests, Linting & 50-Pair Evaluation
```powershell
uv run --frozen ruff check src/ scripts/ tests/
uv run --frozen ruff format --check src/ scripts/ tests/
uv run --frozen pytest tests/ -v
uv run --frozen python -m tests.eval_runner --mode full
```

### 4. Custom Local Model (`Meridian-3B-QLoRA`)
1. Generate eval-disjoint splits: `uv run --frozen python -m scripts.generate_finetune_dataset`
2. Train free on Google Colab T4 using [`notebooks/train_meridian_3b_qlora.ipynb`](notebooks/train_meridian_3b_qlora.ipynb) (~40 min)
3. Package into Ollama: `ollama create meridian-3b-qlora -f Modelfile`
4. Run the 3-model ablation table from [`docs/ablation-benchmarks.md`](docs/ablation-benchmarks.md)

---

## \$0 Cloud Deployment Architecture

| Component | Free Hosting Target | Config File |
| :--- | :--- | :--- |
| **Next.js 16 Frontend** | **Vercel** | `frontend/` |
| **FastAPI + ML/ONNX Backend** | **Hugging Face Spaces (Docker CPU Basic, 16 GB RAM)** | [`Dockerfile`](Dockerfile) |
| **Production Checkpointer** | **Neon Serverless Postgres** | `CHECKPOINTER_TYPE=postgres` |
| **Custom Model Weights** | **Hugging Face Hub (`GGUF Q4_K_M`)** | [`Modelfile`](Modelfile) |
| **CI/CD Quality Gates** | **GitHub Actions (`fast-eval` on PR, `full-eval` manual)** | [`.github/workflows/eval.yml`](.github/workflows/eval.yml) |

---

## Project Documentation Map
- [`phases.md`](phases.md) — Complete 10-phase roadmap & progress tracker
- [`decisions.md`](decisions.md) — Living plain-English & technical Architecture Decision Log
- [`prd.md`](prd.md) · [`architecture.md`](architecture.md) · [`api-spec.md`](api-spec.md) · [`design.md`](design.md) · [`rules.md`](rules.md)
- [`mentor-project-presentation.md`](mentor-project-presentation.md) — Civil Engineering analogies & viva prep
- [`docs/eval-dataset-spec.md`](docs/eval-dataset-spec.md) · [`docs/fine-tuning-spec.md`](docs/fine-tuning-spec.md) · [`docs/ablation-benchmarks.md`](docs/ablation-benchmarks.md) · [`docs/interview-cheat-sheet.md`](docs/interview-cheat-sheet.md)
