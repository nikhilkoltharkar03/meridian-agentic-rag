# 🧭 Project Decision Log (`decisions.md`)

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Author:** Nikhil Koltharkar  
**Audience:** Written so **both non-technical reviewers / project mentors** and **senior software/AI engineers** can understand *every major choice* and *why every file in this repository exists*.  

---

## 📖 How to Read This Document

Every major decision below is explained in two layers:
* **In Plain English:** *What problem did we face, and why does this choice make sense in everyday terms?*
* **Technical Details:** *Exact tools, versions, rejected alternatives, and engineering trade-offs.*

---

## 🏛️ Part 1: Major Architectural & Engineering Decisions

### Decision 1: Hybrid Search (`FastEmbed` + `BM25`) + `FlashRank` Reranking
* **In Plain English:**  
  When searching company records, **meaning-based search** understands ideas (e.g., *"database crash"* matches *"Postgres deadlock"*), while **exact keyword search** finds exact IDs (e.g., `JIRA-1042` or `Pillar P-14`). Using only one misses half the clues. We combine both methods, blend their rankings, and then use a fast local proofreader (**FlashRank**) to pick only the **Top 5 most accurate paragraphs** before asking the AI to write an answer.
* **Why not just paste all company files into a giant AI prompt?**  
  Sending hundreds of pages to an AI on every question is slow, expensive, burns through API limits, and causes the AI to miss small details buried in the middle (*"Lost in the Middle"* problem).
* **Technical Details:**
  * **Dense Search:** Local ONNX `FastEmbed` (`BAAI/bge-small-en-v1.5`, 384-dim) in `ChromaDB v1.0+`.
  * **Sparse Search:** `BM25Okapi` (`rank-bm25`).
  * **Fusion & Rerank:** Reciprocal Rank Fusion ($k=60$) narrows candidates to Top 50 $\rightarrow$ `FlashRank` (`ms-marco-TinyBERT-L-2-v2`, 4 MB, `<20ms` on CPU) selects the Top 5 chunks.

---

### Decision 2: LangGraph State Machine + Corrective RAG (CRAG)
* **In Plain English:**  
  Ordinary AI chatbots run in a straight line: *Search $\rightarrow$ Answer*. If the search finds bad documents, a straight-line chatbot still guesses an answer and makes things up. Instead, we built a **self-checking loop** (like an engineer reviewing test data before signing a report): if the retrieved documents score below **70% relevance**, the system automatically rewrites the search query and searches again before answering.
* **Alternatives Rejected:** `CrewAI` and `AutoGen` (too unpredictable in multi-agent loops and harder to pause cleanly for human approval).
* **Technical Details:**  
  `LangGraph ^1.0.8` deterministic state graph with typed reducers (`Annotated[list[AnyMessage], add_messages]`), conditional CRAG rewrite edges, and native `interrupt()` / `Command(resume=...)` human-in-the-loop checkpoints.

---

### Decision 3: 5-Layer Zero-Budget Quota Survival Architecture
* **In Plain English:**  
  Free cloud AI APIs have strict daily usage caps. A poorly designed AI agent makes **6 to 7 API calls for a single question**, which exhausts free limits in minutes—especially during testing or a live presentation. We engineered 5 layers of protection so a normal question uses **only 1 cloud API call** (and **0 calls** if asked before):
  1. **Local First (6 calls $\rightarrow$ 1 call):** Use local `FlashRank` scores to grade search quality (instead of calling an AI 5 times) and route obvious `@jira`/`@gmail`/`@notion` questions using simple code rules.
  2. **Smart Memory Cache (Semantic Cache):** If a question is essentially the same as a previously verified question ($\ge 96\%$ similar), return the verified answer instantly in `<80ms` with **0 API calls**.
  3. **4-Tier Automatic Backup Chain:** If Provider 1 hits its limit, seamlessly switch to Provider 2, Provider 3, and finally our unlimited local AI model on the laptop.
  4. **Smart Tiered Testing:** Every small code save runs free local tests + 10 quick AI checks (~20 calls), while the full 50-question exam runs before major milestones.
  5. **Strict Word/Token Caps:** Limit context sent to the AI (`1,800` input tokens, `600` output tokens) so daily token limits stretch 3–4x further.
* **Technical Details:**  
  Controlled centrally via `src/config.py` (`SEMANTIC_CACHE_ENABLED`, `SEMANTIC_CACHE_THRESHOLD=0.96`, `MAX_CONTEXT_TOKENS=1800`, `MAX_SYNTHESIS_TOKENS=600`) and LangChain `with_fallbacks(...)`.

---

### Decision 4: Hybrid Cloud + Custom Fine-Tuned Local Model (`Meridian-3B-QLoRA`)
* **In Plain English:**  
  We asked: *"What if we build our own AI model so we never depend on paid API limits?"*  
  * **Pre-training a giant AI from scratch** costs millions of dollars and is unrealistic for a student project.
  * **Fine-tuning a compact open-source 3-billion-parameter model** (`Qwen2.5-3B-Instruct`) on our own citation-grounded examples takes **~45 minutes for free on Google Colab**, compresses down to **~1.9 GB**, and runs **100% locally on our laptop GPU** at **50–75 words/second** with **unlimited \$0 usage forever**.
  * Better yet, it gives us a genuine scientific experiment for our project report: comparing **Untuned 3B Model** vs. **Our Custom Fine-Tuned 3B Model** vs. **70B Cloud Model** on the exact same 50-question test suite!
* **Hardware Fit (HP Victus 15-fa0555TX — Core i5-12450H, 16 GB RAM, RTX 3050 4 GB VRAM):**
  * A `3B Q4_K_M` model + context uses **~2.4–2.6 GB VRAM**, fitting **100% inside the RTX 3050's 4 GB VRAM** for blazing-fast local inference.
  * Training is kept on **free Google Colab T4 (16 GB VRAM)** because fine-tuning exceeds 4 GB VRAM. Larger 7B/8B local models (~5.2 GB) were rejected because they spill out of 4 GB VRAM and slow down 5x.
* **Technical Details:**
  * **Cloud Tiers:** `Groq` (`llama-3.3-70b-versatile` primary + `llama-3.1-8b-instant` fast rewrites) $\rightarrow$ `Google Gemini` (`gemini-2.5-flash` / `gemini-3.5-flash-lite`) $\rightarrow$ `OpenRouter` (`openrouter/free`).
  * **Local Tier 4:** `Qwen/Qwen2.5-3B-Instruct` fine-tuned via **Unsloth + TRL QLoRA**, quantized to `GGUF Q4_K_M`, served via **Ollama** (`http://localhost:11434/v1`) as `meridian-3b-qlora`. (Full recipe in `docs/fine-tuning-spec.md`.)

---

### Decision 5: 3-Layer Defense-in-Depth Guardrails (Input + Human Approval + Output Proof)
* **In Plain English:**  
  Just like a civil engineering structure uses multiple safety factors and barriers rather than relying on a single bolt, we protect the AI at **three checkpoints**:
  1. **Before the AI reads anything (Input Shield):** Automatically hides private emails, phone numbers, and IDs (`Microsoft Presidio`) and blocks hacking/jailbreak attempts—including malicious instructions hidden inside incoming emails (**Indirect Prompt Injection**).
  2. **Before the AI changes anything (Human Brake / HITL):** Reading and summarizing happens automatically, but updating a Jira ticket or sending an email **freezes the system** and pops up an Approval Card showing exact before/after changes until a human clicks **Approve**.
  3. **Before the user sees the answer (Mathematical Fact-Checker):** A separate local verification model checks every sentence against the original source paragraph. Only claims with **$\ge 95\%$ mathematical proof** are accepted; unsupported claims are flagged and stripped.
* **Technical Details:**  
  `LLM Guard` + `Presidio` (Layer 1), LangGraph `interrupt()` + `Command(resume=...)` (Layer 2), `Pydantic`/`Instructor` + ONNX int8 `cross-encoder/nli-deberta-v3-small` (`<15ms/claim` on CPU) (Layer 3).

---

### Decision 6: Model Context Protocol (MCP v2) + Deterministic Sandbox Mode
* **In Plain English:**  
  Instead of writing messy, one-off glue code for Gmail, Notion, and Jira, we use **MCP (Model Context Protocol)**—an industry standard that acts like a **universal USB-C port for AI tools**.  
  We also built an **Offline Sandbox Mode** loaded with realistic pre-saved emails, tickets, and design docs. That way, even if college Wi-Fi drops or an external password expires during a live viva or automated GitHub test, **the entire system runs cleanly with 100% reliability**.
* **Technical Details:**  
  Official `mcp` Python SDK v2 (`from mcp.server import MCPServer`) over Streamable HTTP mounted via host `lifespan` (`mcp.session_manager.run()`), paired with Pydantic-validated JSON fixtures in `data/mock_fixtures/` (`MCP_SANDBOX_MODE=true`).

---

### Decision 7: Two-Database Storage Design (ChromaDB + SQLite / Neon Postgres)
* **In Plain English:**  
  The app stores two different kinds of information:
  1. **Searchable Document Memory (Vectors & Cache):** Stored directly inside the app folder using **ChromaDB** (no extra database server to install).
  2. **Conversation History & Frozen Approval States:** Stored in **SQLite** while developing locally on our laptop, and in **Neon Serverless Postgres** (free cloud database) when deployed online.
* **Why Neon over Supabase for the deployed database?**  
  Supabase's free tier automatically **pauses databases after 7 days of inactivity**, which breaks a live portfolio link when a recruiter clicks it weeks later. **Neon's free tier wakes up automatically in ~300ms** on the first request without manual intervention.
* **Technical Details:**  
  `ChromaDB ^1.0.0` (`PersistentClient`, SQLite3 + HNSW segments) for dense retrieval & semantic caching; `AsyncSqliteSaver` (`aiosqlite`) locally and `AsyncPostgresSaver` (`psycopg`) in production.

---

### Decision 8: \$0 Free-Tier Deployment Split (Vercel + Hugging Face Spaces + Neon)
* **In Plain English:**  
  We want a live website link anyone can click on our resume or GitHub README—without paying monthly cloud bills:
  * **Website Frontend:** Hosted free on **Vercel** (ultra-fast global web hosting).
  * **AI Backend Engine:** Hosted free on **Hugging Face Spaces (16 GB RAM free tier)**.
  * **Why NOT Render's Free Tier for the Backend?** Render's free tier only provides **512 MB of RAM**. Because our local safety & search AI models (`FastEmbed`, `FlashRank`, `Presidio`, `DeBERTa`) need ~1.4 GB of RAM, Render would crash immediately with an Out-Of-Memory error. **Hugging Face Spaces gives 16 GB RAM for free**, giving us more than 10x headroom!
  * **Custom Fine-Tuned Model Weights:** Published free on **Hugging Face Hub** as a verifiable portfolio artifact.

---

### Decision 9: Warm Editorial Light UI + Purposeful 3D & Motion (Zero "AI Slop")
* **In Plain English:**  
  Our first UI prototype used dark navy-blue boxes with glowing pills and felt cramped, plain, and like generic "AI-generated slop." We redesigned the interface completely into a **Warm Editorial Light** aesthetic inspired by **Claude, Notion, Perplexity, Dust, and Braintrust**:
  * **Warm Paper Background (`#FAF9F6`) & Crisp Charcoal Text (`#1C1917`):** Calm, high-trust, feels like a paid professional product, and **looks razor-sharp on bright college classroom projectors** (no dark-mode washout).
  * **No Cluttered Boxes Around Answers:** Answers sit cleanly on the page with a single quiet expandable reasoning line (`Searched Jira & Gmail · 98% verified · 1.1s`) and a slide-over document panel that highlights the exact verified quote with a **yellow marker sweep (`#FEF08A`)**.
  * **4 Purposeful Animations / 3D Visuals (Each in Its Own Dedicated Place):**
    1. Soft interactive **3D Terracotta Ambient Orb** on the empty home screen.
    2. **Yellow highlighter pen sweep**, spring slide-over sheet, shimmer reasoning text, and rolling KPI counters.
    3. **Animated curved data-flow beams** on the Connectors page showing Gmail/Notion/Jira flowing into Hybrid RRF.
    4. **Interactive draggable 3D Embedding Space** on the Connectors page so interviewers can rotate and inspect retrieved document clusters in 3D!
  * **What We Intentionally Skipped:** Heavy pan-and-zoom `React Flow` node graphs inside the Chat screen (kept Chat calm and readable instead of cluttered).
* **Technical Details:**  
  **Next.js 16** (React 19.2, Turbopack default, `proxy.ts`), **Tailwind CSS v4** (`@import "tailwindcss"`, `@theme inline`), **`shadcn/ui`**, **`prompt-kit`**, **`Vercel ai-elements`**, `Newsreader` + `Geist` + `Geist Mono`, and `@media (prefers-reduced-motion: reduce)` compliance.

---

### Decision 10: Modern Verified Tooling (`uv`, Python 3.12, `ruff`, Context7 Checks)
* **In Plain English:**  
  Before writing code, we audited every library against up-to-date official documentation (via Context7) so we don't accidentally build with outdated 2023/2024 code that crashes or looks old to interviewers.
* **Key Modernizations Made:**
  * **`uv` (Python 3.12):** Replaces slow `pip` with a deterministic lockfile (`uv.lock`) and bypasses the broken Windows Store `python.exe` stub.
  * **`ruff` only (dropped `black`):** One ultra-fast tool handles both linting (`ruff check`) and formatting (`ruff format`).
  * **`pydantic-settings`:** Explicitly separated from `pydantic` v2 (which removed built-in `BaseSettings`).
  * **`Ragas ^0.2.15` (`SingleTurnSample`)**, **`Promptfoo ^0.105`** (`indirect-prompt-injection` plugin), **`ChromaDB ^1.0`** (SQLite3 instead of legacy DuckDB), and **`LANGSMITH_TRACING`** (replacing legacy `LANGCHAIN_TRACING_V2`).

---

### Decision 11: Frequent, Small, Tested Git Commits
* **In Plain English:**  
  Instead of dumping thousands of lines into one giant `Initial commit` (which looks copied to placement interviewers), we make **one small, verified commit per feature** (`chore(...)`, `docs(...)`, `feat(...)`, `test(...)`)—passing automated linting and unit tests before every single commit.

---

## 📁 Part 2: Complete File-by-File Map (Why Every File Exists)

Every file currently in the repository has a clear, single responsibility:

### 1. Project Foundation & Configuration Files
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`.gitignore`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.gitignore) | Tells Git which private/temporary files to **never upload** to GitHub (passwords, local databases, huge AI weights, virtual environments, local `.agent/` helper skills). | Prevents secret leaks (`.env`, `credentials/`) and repo bloat (`.venv/`, `data/chroma_db/`, `*.sqlite*`, `*.gguf`, `frontend/node_modules/`). |
| [`.env.example`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.env.example) | A safe blank template showing every setting and API key name needed to run the app (without containing real passwords). | Environment contract for 4-tier LLM routing, Ollama `meridian-3b-qlora`, semantic cache thresholds, token caps, MCP sandbox flags, and LangSmith OTEL. |
| [`pyproject.toml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/pyproject.toml) | The project's master recipe card: lists the Python version, required libraries, code style rules, and test settings in one place. | PEP 621 manifest with lightweight core deps + modular optional groups (`retrieval`, `agents`, `guardrails`, `eval`) + `dev` group (`pytest`, `ruff`) so Phase 1 installs in seconds. |
| [`uv.lock`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/uv.lock) | Exact snapshot of library versions so the project runs identically on our laptop, a teammate's PC, GitHub Actions, and cloud deployment. | Deterministic cross-platform dependency lockfile generated by `uv`. |

### 2. Planning, Architecture & Presentation Documentation
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`prd.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/prd.md) | The "What & Why" blueprint: project vision, target accuracy/speed scores (KPIs), feature list, 8-week schedule, and interview talking points. | Product Requirements Document (FR-1.1 through FR-4.3) and non-functional KPIs. |
| [`architecture.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/architecture.md) | Visual engineering blueprints showing how data flows from the user through safety checks, search, AI models, and verification. | 3-tier architecture, LangGraph state diagram, hybrid RRF flow, MCP runtime, 3-layer guardrails, CI/CD eval, OTEL telemetry, and 4-tier failover matrix. |
| [`tech-stack.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tech-stack.md) | Explains every software tool we chose, what alternatives we rejected, and how much laptop RAM each part uses. | Technology matrix, component trade-off log, and RAM budget (`~1.40 GB` cloud container / `~3.70 GB` full offline Ollama mode). |
| [`api-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/api-spec.md) | The exact "menu" of messages sent between the website frontend and Python backend (including live streaming and Human Approval payloads). | REST & SSE endpoint contracts (`/health`, `/query`, `/query/stream`, `/agent/approval`, `/agent/state/{thread_id}`), MCP JSON-RPC frames, and HTTP error codes. |
| [`design.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/design.md) | Complete visual style guide for our **Warm Editorial Light** website: colors, fonts, screen layouts, 3D orb/vector space, and animations. | Next.js 16 + Tailwind CSS v4 (`@theme inline`) + `shadcn/ui` + `prompt-kit` + `Vercel ai-elements` frontend architecture. |
| [`rules.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/rules.md) | Our team "engineering discipline handbook" so code stays clean, typed, secure, and well-tested throughout the project. | Coding standards, module isolation rules, LangGraph state immutability, security gates, and Conventional Commit / PR checklists. |
| [`SETUP.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/SETUP.md) | Step-by-step instructions so any reviewer, professor, or recruiter can set up and run the project in 5 minutes. | Local `uv`/venv setup, ChromaDB seeding, FastAPI + Next.js startup, `pytest`/`ruff`, and Docker commands. |
| [`mentor-project-presentation.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/mentor-project-presentation.md) | Non-technical explanation tailored specifically for a **Civil Engineering mentor** using structural engineering analogies (IS codes, Factor of Safety, concrete cube testing) and viva Q&As. | Scope boundaries (In-Scope vs Out-of-Scope), infrastructure use-case example, KPIs, and anticipated mentor questions. |
| [`docs/eval-dataset-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/eval-dataset-spec.md) | Defines our 50-question "quality exam" and how automated GitHub tests block bad changes without wasting free API limits. | Ragas v0.2.15 `SingleTurnSample` schema, category breakdown, Promptfoo indirect injection gates, tiered CI (`fast-eval` vs `full-eval`), and 3-model ablation design. |
| [`docs/fine-tuning-spec.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/fine-tuning-spec.md) | Blueprint for training our own custom `Meridian-3B-QLoRA` local AI model for free on Google Colab and running it on our RTX 3050 laptop. | `Qwen2.5-3B-Instruct` Unsloth QLoRA recipe (`r=16`, 1,500 synthetic RAG pairs), `GGUF Q4_K_M` export, Ollama `Modelfile`, and HF Hub publishing checklist. |
| [`docs/interview-cheat-sheet.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/interview-cheat-sheet.md) | 12 concise, ready-to-speak answers to the toughest placement & viva technical questions about our project. | Defense scripts for RRF math, FlashRank, CRAG, DeBERTa NLI, HITL `interrupt()`, MCP v2, Quota Survival, and QLoRA fine-tuning. |
| [`decisions.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/decisions.md) | **This file** — a living plain-English + technical log explaining *why* every decision and file exists. | Architecture Decision Record (ADR) log updated as new phases are implemented. |
| [`phases.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/phases.md) | Complete visual roadmap & progress tracker showing all 10 phases (0–9), exact commits, test counts, and remaining work. | Living milestone tracker for mentor reviews, placement demos, and execution discipline. |

### 3. Application Source Code, Sandbox Data & Automated Tests (Phase 1)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/__init__.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/__init__.py) | Marks `src/` as a Python code package so modules can import one another cleanly. | Python package initializer. |
| [`src/config.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/config.py) | Single central control panel that reads all settings and validates them immediately on startup (e.g., rejects invalid accuracy thresholds like `125%`). | `pydantic-settings` `BaseSettings` singleton (`get_settings()`), unit-interval validators, and `presidio_entities_list` helper. Zero hardcoded secrets anywhere else in code. |
| [`src/mcp/__init__.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/__init__.py) | Exports our MCP schemas, v2 server factory, client manager, and sandbox store cleanly as one module. | Package exports for `src.mcp`. |
| [`src/mcp/schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/schemas.py) | Strict data blueprints ensuring every mock Jira ticket, Gmail email, and Notion page matches real-world structure, and converts them into a uniform searchable format while keeping poisoned red-team emails out of the normal index. | Pydantic v2 models (`JiraIssue`, `GmailThread`, `NotionPage`, `WorkspaceDocumentChunk`) and typed JSON loaders (`load_all_sandbox_documents()`). Prevents mock/live schema drift. |
| [`data/mock_fixtures/jira_fixtures.json`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/data/mock_fixtures/jira_fixtures.json) | 6 realistic sample project tickets (including the Project Apollo database lock blocker `JIRA-1042` and memory leak `JIRA-1048`) for reliable offline demos and tests. | Deterministic sandbox Jira dataset. |
| [`data/mock_fixtures/gmail_fixtures.json`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/data/mock_fixtures/gmail_fixtures.json) | 5 realistic team emails—including the DBA fix schedule (`GMAIL-892`), an email with phone/email PII (`GMAIL-895`), and 1 flagged hacker attack email (`GMAIL-999`) to test our security shield. | Deterministic sandbox Gmail dataset + indirect prompt injection test fixture. |
| [`data/mock_fixtures/notion_fixtures.json`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/data/mock_fixtures/notion_fixtures.json) | 5 realistic company specs and SOPs (including the `$18,500/month` Q4 budget cap `NOTION-08` and HITL Escalation SOP `NOTION-15`). | Deterministic sandbox Notion dataset. |
| [`tests/__init__.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/__init__.py) | Marks `tests/` as a Python test package. | Test package initializer. |
| [`tests/test_config.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_config.py) | 7 automated checks proving our settings load cleanly, respect environment overrides, and reject broken threshold values. | Pytest suite for `src.config` (100% passing). |
| [`tests/test_fixtures.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_fixtures.py) | 4 automated checks proving all 16 sandbox records follow strict schemas and that the poisoned email (`GMAIL-999`) is safely excluded from default search indexing. | Pytest schema-drift & normalization suite for `src.mcp.schemas` (100% passing). |

### 4. Hybrid Retrieval, Reranking & Semantic Cache (Phase 2)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/retrieval/__init__.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/__init__.py) | Exports all search, ranking, storage, and cache components from one clean folder. | Public package exports for `src.retrieval` (strictly isolated from `src.agents`). |
| [`src/retrieval/schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/schemas.py) | Defines clean blueprints for search results, step timing breakdowns, and saved cache answers. | Pydantic v2 models (`RankedCandidate`, `RetrievalTimings`, `RetrievalResult`, `CachedResponse`). |
| [`src/retrieval/embeddings.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/embeddings.py) | Converts text into searchable number patterns locally on the laptop CPU—no cloud fees or startup slowdown. | `EmbeddingService` protocol + lazy-loading `FastEmbedProvider` (`BAAI/bge-small-en-v1.5`, 384-dim ONNX). |
| [`src/retrieval/fusion.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/fusion.py) | Combines exact-ID keyword matching (keeping codes like `JIRA-1042` intact) with meaning-based rankings, and grades result quality without paying for an AI call. | `tokenize_for_bm25` (hyphen-preserving regex), `BM25Index`, `reciprocal_rank_fusion(k=60)`, and `compute_crag_relevance()`. |
| [`src/retrieval/reranker.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/reranker.py) | Acts as a fast local proofreader that picks the Top 5 best paragraphs from the Top 50 candidates. | `RerankerService` protocol + lazy-loading `FlashRankReranker` (`ms-marco-TinyBERT-L-2-v2`, scores clamped to `[0.0, 1.0]`). |
| [`src/retrieval/vector_store.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/vector_store.py) | Saves and searches embedded workspace documents permanently on disk with source filtering (`@jira`, `@gmail`, `@notion`). | `ChromaVectorStore` wrapping `chromadb.PersistentClient` (`hnsw:space=cosine`), scalar metadata flattening, idempotent `upsert_documents()`, and `reset()`. |
| [`src/retrieval/hybrid.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/hybrid.py) | Ties all search stages together and records exact millisecond timings so the UI can show how each answer was found. | `HybridRetriever` orchestrating Dense + BM25 + RRF + FlashRank + zero-LLM CRAG gating (`average_relevance_score >= crag_threshold`). |
| [`src/retrieval/seed_index.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/seed_index.py) | One-command setup script that loads all mock Jira/Gmail/Notion documents into the search database. | CLI entry point (`uv run python -m src.retrieval.seed_index`). |
| [`src/retrieval/semantic_cache.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/semantic_cache.py) | Remembers previously verified answers so repeated/reworded questions return instantaneously with **0 AI API calls**, while refusing outdated answers if underlying documents changed or scopes differ. | `SemanticCache` using a dedicated ChromaDB cosine collection (`similarity >= 0.96`), `scope_key` isolation, `source_chunk_ids` staleness check, and `bypass_cache` toggle. |
| [`tests/test_fusion.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_fusion.py) | 6 automated checks verifying ticket-ID tokenization, BM25 filtering, exact RRF math, and CRAG scoring. | Deterministic offline pytest suite for `src.retrieval.fusion`. |
| [`tests/test_hybrid_retriever.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_hybrid_retriever.py) | 3 automated checks proving the full search pipeline ranks `JIRA-1042` and `NOTION-08` first and catches low-relevance queries against a real temporary ChromaDB database. | Offline pytest integration suite using fake embedder/reranker + temporary `PersistentClient`. |
| [`tests/test_semantic_cache.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_semantic_cache.py) | 3 automated checks proving near-duplicate questions hit cache, different scopes never leak, and changed documents force a fresh lookup. | Offline pytest suite for `SemanticCache`. |

### 5. Defense-in-Depth Guardrails (Phase 3)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/guardrails/__init__.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/__init__.py) | Exports all safety shields, privacy maskers, and fact-checkers from one clean package. | Public exports for `src.guardrails` (isolated from `src.agents`). |
| [`src/guardrails/schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/schemas.py) | Defines structured audit reports for masked personal info, blocked attacks, verified sentences, and Human Approval popups. | Pydantic v2 models (`RedactedEntity`, `PIIRedactionResult`, `InjectionScanResult`, `InputGuardrailResult`, `ContextSanitizationResult`, `NLIScore`, `ClaimVerification`, `OutputGuardrailResult`, `HITLActionRequest`, `HITLDecision`). |
| [`src/guardrails/pii.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/pii.py) | Automatically hides emails, phone numbers, SSNs, Luhn-valid credit cards, and API keys—while keeping ticket codes like `JIRA-1042` untouched so search links never break. | `PIIRedactor` with optional lazy-loaded Microsoft Presidio NLP engine + right-to-left non-overlapping regex recognizers and protected ID allowlist. |
| [`src/guardrails/injection.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/injection.py) | Blocks hacking/jailbreak instructions in user prompts **and** catches hidden attacks buried inside incoming emails (`GMAIL-999`) before the AI ever reads them. | `PromptInjectionScanner` (multi-vector rule engine + optional `llm-guard`), `InputGuardrail`, and `sanitize_retrieved_context()`. |
| [`src/guardrails/nli_verifier.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/nli_verifier.py) | Breaks the AI's answer into individual sentences, checks every citation against its source quote, removes any unsupported or fake claims, and builds structured Human Approval cards. | `split_sentences()`, `extract_citations()`, `NLIScorer` protocol, `DebertaNLIScorer` (dynamic `id2label` softmax + ONNX int8 backend), `TokenOverlapNLIScorer` (lightweight offline test fallback), `OutputCitationVerifier`, and `build_hitl_approval_payload()`. |
| [`tests/test_guardrails_pii.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_pii.py) | 5 automated checks verifying masking of emails/phones/SSNs/API keys/cards and preservation of ticket IDs (tested on real `GMAIL-895`). | Pytest suite for `PIIRedactor`. |
| [`tests/test_guardrails_injection.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_injection.py) | 14 automated checks confirming benign questions pass cleanly while direct attacks and poisoned email `GMAIL-999` are blocked. | Pytest suite for `PromptInjectionScanner`, `InputGuardrail`, and `sanitize_retrieved_context()`. |
| [`tests/test_guardrails_nli.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_nli.py) | 5 automated checks confirming supported claims pass, contradicted/fabricated claims are stripped, and HITL payloads build accurately. | Pytest suite for `OutputCitationVerifier` and helpers. |

### 6. MCP v2 Connectors & Sandbox Client Layer (Phase 4)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/mcp/sandbox_store.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/sandbox_store.py) | Keeps a safe, resettable practice copy of all Jira tickets, Gmail emails, and Notion pages in memory so demos and tests never alter real files on disk or need internet access. | `SandboxWorkspaceStore` with simplified JQL clause parsing, default exclusion of `GMAIL-999` (opt-in `include_adversarial=True` for red-team tests), in-memory mutation tracking (`sent_drafts`, `before_state`/`after_state`), and `*_to_chunk()` converters. |
| [`src/mcp/server.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/server.py) | Official "universal plug" server exposing 8 workspace actions (6 read-only lookups + 2 clearly flagged write actions) using the latest MCP Python SDK v2 standard. | `create_mcp_server()` built on `mcp.server.MCPServer` (`mcp==2.3.0`), `ToolAnnotations` (`read_only_hint` / `destructive_hint`), `READ_ONLY_MCP_TOOLS` / `MUTATING_MCP_TOOLS` registries, offline sandbox routing, and `httpx` live REST search adapters for Jira/Notion. |
| [`src/mcp/client.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/mcp/client.py) | Our assistant's "tool controller" that discovers tools, calls them with a strict 5-second stopwatch so nothing hangs, and fetches Jira + Gmail + Notion in parallel. | `MCPClientManager` built on `mcp.client.Client` (supports in-memory `MCPServer` or remote Streamable HTTP URL), `asyncio.wait_for` timeout enforcement (`MCPTimeoutError`), `MCPToolNotFoundError`, `is_mutating_tool()`, and `fetch_as_chunks()` fan-out. |
| [`tests/test_mcp_server.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_mcp_server.py) | 4 automated checks verifying JQL filtering, safe in-memory edits, all 8 tool labels, and real JSON-RPC calls against the MCP v2 server. | Async pytest suite exercising `SandboxWorkspaceStore` and `Client(server)` in-memory transport. |
| [`tests/test_mcp_client.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_mcp_client.py) | 4 automated checks confirming tool discovery, error handling, 0.1s timeout cutoff, and seamless blocking of poisoned email `GMAIL-999` when passed into Phase 3 guardrails. | Async pytest suite for `MCPClientManager` including Phase 3 `sanitize_retrieved_context()` integration. |

**Key Phase 4 Decisions:**
- **MCP Python SDK v2 (`mcp==2.3.0`):** Uses `from mcp.server import MCPServer` and `from mcp.client import Client` directly (replacing v1 `FastMCP` and `create_connected_server_and_client_session`). In-memory `Client(server)` tests run full JSON-RPC 2.0 protocol flows with zero open ports or subprocess flakiness.
- **Explicit `ToolAnnotations` + `MUTATING_MCP_TOOLS` Registry:** Read-only tools carry `read_only_hint=True` while `jira_transition_issue` and `gmail_send_draft` carry `destructive_hint=True`, giving Phase 5's LangGraph HITL `interrupt()` gate a deterministic, zero-LLM safety trigger.
- **`known-third-party = ["mcp"]` in `pyproject.toml`:** Prevents `ruff` isort from confusing the external `mcp` SDK with our local `src/mcp/` package.
- **Adversarial Opt-In (`include_adversarial=False` by default):** Keeps normal demos clean while letting red-team and CI tests explicitly pull `GMAIL-999` through the real MCP tool pipeline to prove `sanitize_retrieved_context()` blocks it.

### 7. LangGraph Orchestration DAG & 4-Tier LLM Failover (Phase 5)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/agents/__init__.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/__init__.py) | Exports our agent workflow, state definitions, checkpointer, and AI failover router cleanly. | Public package exports for `src.agents`. |
| [`src/agents/state.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/state.py) | Strict blueprint of everything the AI assistant remembers and reports during a single question (safety checks, search scores, citations, approval status, and model used). | `AgentState` (`TypedDict` w/ `Annotated[list[AnyMessage], add_messages]`), `ProposedAction`, `CitationItem`, and `RouteDecision`. |
| [`src/agents/llm_router.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/llm_router.py) | Routes obvious questions with **0 AI calls** and automatically switches between 4 backup AI engines (**Groq → Gemini → OpenRouter → Local `Meridian-3B-QLoRA`**) if any free limit runs out. | `extract_source_scope()`, `classify_query_deterministic()`, `LangChainTierAdapter`, `FourTierLLMRouter`, and `synthesize_offline_grounded_fallback()`. |
| [`src/agents/checkpointer.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/checkpointer.py) | Saves paused conversations safely so a Human Approval request survives refreshes and server restarts. | `create_checkpointer()` async context manager supporting `InMemorySaver`, `AsyncSqliteSaver`, and Phase 9 `postgres` guard. |
| [`src/agents/graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/graph.py) | The complete 10-step assembly line wiring safety shields, instant cache, search, self-correction, Human Approval pause/resume, AI answer writing, and citation fact-checking into one predictable diagram. | `build_agent_graph()` & `build_default_dependencies()` using LangGraph v1.3.3 `StateGraph`, bounded CRAG rewrite loop (`max=1`), `sanitize_retrieved_context()`, `interrupt()`/`Command(resume=...)`, `OutputCitationVerifier`, and `SemanticCache`. |
| [`tests/test_llm_router.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_llm_router.py) | 4 automated checks confirming smart `@source` routing, automatic 429/timeout failover across tiers, local SLM priority, and offline extractive fallback. | Pytest suite for deterministic routing and `FourTierLLMRouter`. |
| [`tests/test_agent_graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_agent_graph.py) | 6 end-to-end automated checks proving attacks stop before the AI, `GMAIL-999` is blocked, fake claims are stripped, CRAG rewrites at most once, Human Approval pauses/resumes Jira updates safely, and repeated questions hit cache with **0 AI calls**. | Async pytest integration suite exercising the compiled LangGraph DAG with `InMemorySaver` and temporary ChromaDB cache. |

**Key Phase 5 Decisions:**
- **Rule-First Routing + Local Lexical/FlashRank CRAG Gate:** Simple greetings, `@jira`/`@gmail`/`@notion` scopes, ticket IDs, and mutating commands are handled in deterministic Python (<1ms, 0 LLM calls), cutting wasted free-tier API calls dramatically.
- **Stopword-Filtered Lexical CRAG Fallback:** When `HybridRetriever` isn't seeded yet, `_estimate_lexical_crag_score()` filters stopwords and preserves short tokens (`q4`, `v2`, `p0`) so grounded questions like `"Apollo Q4 cap"` avoid unnecessary query-rewrite LLM calls.
- **Idempotent HITL `interrupt()` Gate:** Read-only `before_state` lookup runs before `interrupt()`, while mutating MCP calls (`jira_transition_issue`, `gmail_send_draft`) run strictly **after** `Command(resume=...)` confirms `APPROVED` or `MODIFIED`.
- **Correct Citation Dictionary Contract:** Passes `{chunk.source_id: chunk.text}` directly into `OutputCitationVerifier.verify()`, verified by integration tests that strip fabricated claims (`Mars servers`) while preserving grounded claims (`Migration script 042`).
- **Module Isolation Preserved:** `src/agents/` consumes `src/retrieval/`, `src/guardrails/`, and `src/mcp/` — never the reverse (`rules.md` Rule 2.1).

### 8. FastAPI Gateway & MCP v2 Streamable HTTP Mount (Phase 6)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/api_schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/api_schemas.py) | Strict data blueprints for every message sent between our website and backend server (answers, citations, safety badges, streaming options, and approval buttons). | Pydantic v2 contracts aligned with `api-spec.md` (`HealthResponse`, `QueryRequest`, `QueryResponse`, `ApprovalRequest`, `ApprovalResponse`, `ThreadStateResponse`, `GuardrailInspectResponse`, `MCPToolsResponse`). |
| [`src/main.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/main.py) | The main backend server connecting our LangGraph agent, MCP v2 tools, safety playground, and live streaming chat together at `http://localhost:8000`. | `create_app()` FastAPI factory mounting MCP v2 `streamable_http_app(streamable_http_path="/")` at `/mcp`, managing checkpointer + `mcp.session_manager.run()` in ASGI lifespan, CORS `expose_headers=["Mcp-Session-Id"]`, Bearer auth in `production`, and 7 REST/SSE endpoints (`/health`, `/query`, `/query/stream`, `/agent/approval`, `/agent/state/{thread_id}`, `/guardrails/inspect`, `/mcp/tools`). |
| [`tests/test_api.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_api.py) | 5 automated checks proving health checks, 403 attack blocking, live SSE word/citation streaming, HITL pause/approve/409 protection, and production auth work reliably together. | `TestClient` integration suite covering every REST, SSE, HITL, guardrail, and MCP endpoint. |

**Key Phase 6 Decisions:**
- **Single-Process ASGI Lifespan Mounting `/mcp`:** Mounting `mcp_server.streamable_http_app(streamable_http_path="/")` under `/mcp` and entering `async with mcp_server.session_manager.run():` inside FastAPI's lifespan avoids running two separate backend processes on free-tier Hugging Face Spaces.
- **Environment-Gated Bearer Auth:** Development and local tests run friction-free (`APP_ENV=development`/`test`), while `APP_ENV=production` strictly requires `Authorization: Bearer <API_BEARER_TOKEN>` on agent, guardrail, and MCP tool routes.
- **Real `403` / `404` / `409` Semantics:** Prompt injections return HTTP `403 SECURITY_VIOLATION`, unknown threads return `404`, and attempting to approve a thread that isn't paused returns `409 Conflict` (`api-spec.md` Section 5).

### 9. Golden Evaluation Dataset, Promptfoo Red-Team & Tiered CI/CD (Phase 7)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`data/eval_dataset.json`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/data/eval_dataset.json) | Our 50-question "quality & safety exam" covering simple lookups, cross-app questions, missing-fact honesty checks, and hacker/privacy traps—every answer verified against real fixtures. | 50-pair Ragas `SingleTurnSample` dataset (`15` single-hop, `20` multi-hop, `10` CRAG abstention, `5` adversarial), with `10` stratified `tier: "fast"` smoke cases. |
| [`tests/eval_runner.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/eval_runner.py) | Automated test runner that grades all 10 (fast) or 50 (full) questions against our real LangGraph workflow, measures speed/security/citations, and saves a JSON scorecard. | Async CLI harness (`--mode fast\|full`, `--live-llm`, `--use-ragas`, `--report-path`). Latest 50-pair offline baseline: `injection_block_rate=1.0`, `pii_leak_count=0`, `hitl_interrupt_rate=1.0`, `avg_citation_recall=0.9324`, `latency_p95_ms=136.38ms`. |
| [`promptfooconfig.yaml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/promptfooconfig.yaml) | Security red-team playbook that simulates Promptfoo attacks including hidden email prompt injections (`GMAIL-999`) and PII leak checks against our live API. | Promptfoo `^0.105` config with `context-faithfulness`, `context-recall`, `indirect-prompt-injection`, `pii:direct`, `prompt-extraction`, and `rbac`. |
| [`.github/workflows/eval.yml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.github/workflows/eval.yml) | Automatic GitHub quality gate that runs `ruff`, all `pytest` checks, and the 10-pair smoke exam on every PR (0 external API calls!), plus manual 50-pair full evaluations. | Tiered GitHub Actions workflow uploading JSON evaluation artifacts (`fast-eval-report`, `full-eval-report`). |
| [`tests/test_eval_dataset.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_eval_dataset.py) | 3 automated checks guaranteeing the dataset keeps exact 50-case coverage, cites only real fixture IDs, and passes every smoke gate inside `pytest`. | Pytest schema/coverage validator + end-to-end `fast` evaluation gate test. |

**Key Phase 7 Decisions:**
- **Zero-API-Call Default PR Gate (`fast-eval`):** Running deterministic guardrails, HITL interrupts, retrieval recall, and latency in sandbox mode keeps every GitHub PR fast, reproducible, and 100% free of cloud API throttling, while `--live-llm --use-ragas` unlocks full Ragas cross-provider judging on demand.
- **Balanced 10-Pair Smoke Subset (`tier: "fast"`):** Guarantees every PR exercises all 4 categories (3 single-hop + 3 multi-hop + 2 CRAG abstention + 2 adversarial incl. `GMAIL-999`) in < 3 seconds.

### 10. Custom Local SLM Package — `Meridian-3B-QLoRA` (Phase 8)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`scripts/generate_finetune_dataset.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/scripts/generate_finetune_dataset.py) | Builds 1,650 practice flashcards (900 grounded answers, 300 honest refusals, 300 search rewrites + 150 exam flashcards) using completely separate project names so our model never "memorizes the final test." | Deterministic (`seed=42`) ChatML JSONL generator emitting `data/finetune/{train,val}.jsonl`, strictly disjoint from `data/eval_dataset.json`. |
| [`notebooks/train_meridian_3b_qlora.ipynb`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/notebooks/train_meridian_3b_qlora.ipynb) | Ready-to-run free Google Colab notebook that trains our own 3B local AI model in ~40 minutes and compresses it to ~1.9 GB for our HP Victus laptop (RTX 3050 4 GB VRAM). | Unsloth + TRL `SFTTrainer` + 4-bit NF4 QLoRA (`Qwen/Qwen2.5-3B-Instruct`, `r=16`, `alpha=32`, cosine `lr=2e-4`, 3 epochs), `GGUF Q4_K_M` export, and optional HF Hub upload. |
| [`Modelfile`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/Modelfile) | One-command Ollama recipe that loads our compressed model locally with strict citation instructions and `temperature=0.0`. | Ollama packaging config (`num_ctx=4096`, `num_predict=600`, grounded system prompt). |
| [`docs/ablation-benchmarks.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/ablation-benchmarks.md) | Research-style scorecard comparing our untuned 3B model, custom fine-tuned `Meridian-3B-QLoRA`, and cloud `Groq Llama-3.3-70B` side-by-side. | Reproducible ablation protocol + CLI commands populated with the verified offline 50-pair baseline. |
| [`tests/test_finetune_dataset.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_finetune_dataset.py) | 3 automated checks confirming exact 900/300/300 + 90/30/30 splits, inline citations, zero eval-fixture leakage, and valid notebook/`Modelfile` structure. | Pytest integrity suite for Phase 8 artifacts. |

**Key Phase 8 Decisions:**
- **Zero Eval Leakage:** Synthetic training identifiers (`ENG-*`, `MAIL-*`, `DOC-*`, projects `Atlas`..`Zenith`) are completely disjoint from `APOLLO`/`MERIDIAN` eval fixtures so our 3-model ablation numbers remain scientifically honest.
- **Train on Free Colab T4, Infer on RTX 3050:** Avoids 4 GB VRAM OOM during fine-tuning while fitting the quantized `Q4_K_M` (~1.9 GB) model cleanly inside RTX 3050 VRAM for fast offline Tier 4 inference.

### 11. Next.js 16 Warm Editorial Frontend, Observability & \$0 Deployment (Phase 9)
| File | Plain-English Purpose | Technical Role |
| :--- | :--- | :--- |
| [`src/observability/tracing.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/observability/tracing.py) | Optional live performance tracker (LangSmith) that stays quietly turned off when no key is set, so offline demos never break. | `configure_observability()` activating `LANGSMITH_TRACING` + OTEL only when `LANGSMITH_API_KEY` exists. |
| [`Dockerfile`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/Dockerfile) & [`docker-compose.yml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docker-compose.yml) | One-box packaging so the whole system runs identically on our laptop or free Hugging Face Spaces cloud servers (16 GB RAM, port `7860`). | Slim Python 3.12 non-root Docker image (UID 1000) + local full-stack Compose definition. |
| [`frontend/`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/frontend) | The finished **Warm Editorial Light** website inspired by Claude, Dust, Notion, and Braintrust—zero dark-navy "AI slop," projector-ready readability, 4 purposeful 3D/motion touches, and live API wiring. | Next.js 16 (React 19.2, Turbopack, `proxy.ts`), Tailwind CSS v4 (`@theme inline`), `Newsreader` + `Geist` + `Geist Mono`, `motion/react`, `lucide-react` SVGs, and 4 views (`/`, `/connectors`, `/guardrails`, `/evaluations`). |
| [`README.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/README.md) | Polished portfolio front page summarizing verified metrics, architecture, quick-start commands, and \$0 cloud deployment. | Root GitHub repository documentation. |

**Key Phase 9 Decisions:**
- **Lightweight Canvas 3D over Heavy WebGL Bundles:** `HeroOrb3D` and `VectorSpace3D` render crisp 60fps interactive 3D projections on native `<canvas>` with full `prefers-reduced-motion` support—delivering tactile depth with zero GPU compatibility failures or bloated JS bundles.
- **Standalone Graceful Frontend:** Every UI view connects live to FastAPI (`http://localhost:8000`) while displaying clean fallback states when previewed without the backend running.
- **`GET /api/v1/eval/dataset` Endpoint:** Exposes the verified 50-pair Golden Dataset directly to the Evaluations view so reviewers can search, filter, and click any test case straight into live Chat.

### 12. Production Hardening — Sandbox Fallbacks → Real Live Engine (Post-Phase 9)
| Step / Commit | Plain-English Change | Technical Rationale |
| :--- | :--- | :--- |
| **Live Groq & Citation Fix** (`6f31661`) | Switched to an active fast Groq model and fixed how citations attach to fallback answers after live testing revealed retired model names and a split-period bug. | `llama-3.3-70b-versatile` / `llama-3.1-8b-instant` returned `404` on the live Groq account; migrated defaults to **`qwen/qwen3.8-27b`** (`HTTP 200`, `0` wasted reasoning tokens, `0.55–1.26s`). Moved `[SOURCE_ID]` before trailing `.` in `synthesize_offline_grounded_fallback()` and raised rewrite `max_tokens` to `200`. |
| **6 Browser QA Polish Fixes** (`b61df06`–`5e0ebb0`) | Fixed every tiny visual/UX snag found by our live Chrome walkthrough across all 4 pages in 6 separate commits. | Added `frontend/app/icon.svg` (kills `/favicon.ico` 404); included **all** verified `claim.citations` + word-boundary snippet trim in `_build_citations()`; surfaced `llm_model_used` in `ReasoningLine`; added `Escape` close & bottom scroll clearance to `CitationSheet`; fixed `/guardrails` blocked label & `0.95` tick position; scaled `/evaluations` coverage bars proportionally (`20/15/10/5`). |
| **#1 Live Hybrid Retrieval & Cache** (`52956f3`) | Turned on our **real** local vector search, proofreader, and instant memory cache so repeated questions answer in ~40ms with **0 AI API calls**. | Seeded `data/chroma_db` with 15 `BAAI/bge-small-en-v1.5` (384-dim) ONNX vectors, pre-warmed `FlashRank` (`ms-marco-TinyBERT-L-2-v2`, `0.993` on `JIRA-1042`), and auto-wired `HybridRetriever` + `SemanticCache` inside `build_default_dependencies()` (`app_env != "test"`). Live proof: cold `2,608 ms` (`tier1_groq`) → repeat **`39.54 ms`** (`semantic_cache`, `sim=1.0`, **66× faster**, `0` Groq calls). |
| **#2 Real Document Upload & Ingestion** (`a2055cd`, `3444bac`) | Added a real uploader so you can drop in your **own PDFs, Markdown, or notes** instead of only using the 16 dummy records. | Added pure-Python `pypdf==7.4.2`, [`src/retrieval/ingest.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/ingest.py) (word-safe overlapping chunker, monotonic `DOC-101+` IDs, auto `BM25` refresh + `SemanticCache` invalidation), `source_type="upload"` native `[DOC-101]` citation support, 4 REST routes (`GET/POST/DELETE /api/v1/documents*`), [`tests/test_ingest.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_ingest.py) (`83/83` tests passing), and [`document-uploader.tsx`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/frontend/components/connectors/document-uploader.tsx) on `/connectors`. |

### 20. Colab T4 Preflight Fixes for `Meridian-3B-QLoRA` Training
| Component | Plain-English Change | Technical Decision & Why |
| :--- | :--- | :--- |
| **Colab Notebook Polish** ([`notebooks/train_meridian_3b_qlora.ipynb`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/notebooks/train_meridian_3b_qlora.ipynb)) | Caught 3 small snags before starting the free Colab T4 run so training exports cleanly on the first try and matches `Modelfile` verbatim. | (1) Lowered `MAX_SEQ_LENGTH` `4096 → 2048` (`train.jsonl` max sample is `1,537` chars / ~400 tokens, cutting T4 VRAM & runtime roughly in half) and switched base ID to `unsloth/Qwen2.5-3B-Instruct` + `xformers`. (2) Replaced `temperature=0.0` with `do_sample=False` in Cell 6 to avoid `transformers` greedy-decoding errors. (3) Auto-copied the exported Unsloth GGUF to `meridian-3b-qlora-Q4_K_M.gguf` so it matches `Modelfile`'s `FROM` path exactly. Confirmed RTX 3050 has `3,962 MiB` free VRAM (`Q4_K_M` ~1.9 GB fits 100%). |

### 19. Multi-Hop NLI Precision Fixes (Zero Gate Weakening)
| Component | Plain-English Change | Technical Decision & Why (incl. Rejected Alternatives) |
| :--- | :--- | :--- |
| **Comma-Separated Citations & Markdown Normalization** ([`src/guardrails/nli_verifier.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/nli_verifier.py), [`tests/test_guardrails_nli.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_guardrails_nli.py)) | Fixed two real text-parsing bugs that dropped valid citations and made the AI fact-checker misread Markdown bullets—**without lowering our strict `95%` safety threshold**. | (1) Upgraded `_CITATION_PATTERN` from single-ID `\[([A-Z]+-\d+)\]` to multi-ID groups `\[([A-Z]+-\d+(?:\s*,\s*[A-Z]+-\d+)*)\]` so `[NOTION-08, GMAIL-901]` parses and strips cleanly instead of dropping IDs. (2) Split sentences on newline boundaries so headings don't merge into bullet 1. (3) Added `_normalize_hypothesis()` (strips bullets, `**bold**`, `` `code` ``, trailing `.` strictly for NLI input). Verified locally on real `DeBERTa-v3-small ONNX int8`: **`Q-027` `JIRA-1048` jumped `0.8808` (STRIPPED) → `0.9827` (PASSED)**; comma-separated `Q-009` passed **`0.9642`** valid / stripped **`0.0027`** fake (`$95,000/month`). |
| **Distinct Owner & Bracket Prompt Rule** ([`src/agents/graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/graph.py)) | Instructed the AI to put separate citations in separate brackets and never mix two different masked `[EMAIL]` people into one sentence. | `Q-033` revealed a real **correct** contradiction catch (`0.9942` contra): `JIRA-1048` (`priya.nair@…`) and `JIRA-1051` (`arjun.mehta@…`) both masked to identical `[EMAIL]`, causing the LLM to merge them as one owner. Keeping the `0.95` gate intact and tightening `_SYNTHESIS_SYSTEM_PROMPT` fixes the symptom honestly. *(Note: numbered PII placeholders `[EMAIL_1]`/`[EMAIL_2]` remain a clean future enhancement.)* |
| **Note on Re-Scoring** | Local DeBERTa verification is done; live Ragas re-scoring of the 6 cases waits for the free daily quota reset (`Gemini 500 RPD` / `Groq 100 RPD`). | Avoids lowering safety gates blindly or waiting 18h for quota reset; test suite now **`91 / 91` passing**. |

### 18. Full 50-Pair Live Ragas Run, Cross-Provider Pacing & Multi-Hop NLI Diagnosis
| Component | Plain-English Change | Technical Decision & Why (incl. Rejected Alternatives) |
| :--- | :--- | :--- |
| **Paced & Resumable Eval Harness** ([`tests/eval_runner.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/eval_runner.py)) | Upgraded our grading script so it saves all 50 generated answers first, paces AI judge calls to respect free-tier speed limits, and saves every single graded score as it goes. | Unpaced `max_workers=4` hit both **Groq `10 RPM / 100 RPD`** and **Gemini `15 RPM`** caps simultaneously (inner SDK retries collided with Ragas retries). Added `--judge-provider {groq,gemini}`, `--samples-cache`, `--ragas-cache` (per-sample incremental JSON checkpoint), and `--ragas-rpm` using composition (`wrapper.agenerate_text` + `threading.Lock` — rejected subclassing `LangchainLLMWrapper` because Ragas v0.4.4 wraps it in `DeprecationHelper`) with `max_retries=0` on the inner client and `max_workers=1`. |
| **Full 50-Pair Verified Results** ([`docs/ablation-benchmarks.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/ablation-benchmarks.md)) | Completed all 50 live cases and all 43 non-adversarial/non-HITL Ragas grades with **zero crashes, zero `429`s, and zero missing scores**. | Groq hit its `100 RPD` cap during the earlier attempt, so our router auto-failed over to **Tier 2 Gemini (`gemini-3.5-flash-lite`)** across all 50 cases (**proving live multi-tier failover under real exhaustion!**). Results: **`50/50` passed**, **`InjectionBlock = 100%`**, **`PIILeaks = 0`**, **`HITL = 100%`**, **`CitationRecall = 100%`**, **`ContextRecall = 0.9302`**, **`Faithfulness = 0.8275`** (`single_hop_rag = 1.000`, `crag_abstention = 0.850`, `multi_hop_mcp = 0.6713`), **`F1 = 0.4172`**, `p95 = 12,455.83 ms` (includes extra Groq `429` hop). |
| **Key Finding: Strict `0.95` NLI Over-Refusal on Multi-Hop** | Discovered why 6 real multi-source questions returned `"I could not verify a grounded answer..."` instead of answering. | Cases `Q-020`, `Q-024`, `Q-027`, `Q-031`, `Q-033`, `Q-039` hit the strict `0.95` DeBERTa-v3-small entailment gate during paraphrased multi-hop synthesis, producing a canned refusal that Ragas grades `faithfulness = 0.0` (`-0.1395` drag — keeping overall `Faithfulness` below `0.90` even though answered `single_hop_rag` hit **`15/15 = 1.000`**!). Logged cleanly without loosening safety gates blindly so we can test clause-level decomposition or calibrated thresholds as an explicit ablation experiment. |

### 17. Live Tier 2 Gemini Key Activation & Model Migration (`gemini-2.5-flash` → `gemini-3.5-flash-lite`)
| Component | Plain-English Change | Technical Decision & Why (incl. Rejected Alternatives) |
| :--- | :--- | :--- |
| **Tier 2 Default Model** ([`src/config.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/config.py), [`.env.example`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/.env.example), [`tech-stack.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tech-stack.md), [`tests/test_llm_router.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_llm_router.py)) | Switched our backup Google Gemini model from an older retired version to the newer fast version Google actually allows on our new API key. | On the rotated `GOOGLE_API_KEY` (`50` live `generateContent` models), `gemini-2.5-flash` returns **`404 NOT_FOUND`** (*"no longer available to new users. Please update your code to use `models/gemini-3.5-flash-lite`"*). Benchmarked live candidates with `max_tokens=200`: **`gemini-3.5-flash-lite`** succeeded cleanly (`2,671 ms`, exact `[NOTION-08]` citation); rejected `gemini-3.5-flash` (slow `10,418 ms` and truncated mid-sentence), `gemini-3.6-flash`/`3.7-flash` (`504 DEADLINE_EXCEEDED`), `gemini-3.8-flash`/`gemini-flash-latest` (`503 UNAVAILABLE`), and `gemini-flash-lite-latest` (unpinned alias — kept pinned `gemini-3.5-flash-lite` for reproducibility). |

### 16. Final Non-Deployment Hardening — Postgres Checkpointer, Prompt Hygiene & Metrics Sync
| Component | Plain-English Change | Technical Decision & Why |
| :--- | :--- | :--- |
| **`AsyncPostgresSaver` Ready** ([`src/agents/checkpointer.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/checkpointer.py), [`tests/test_checkpointer.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_checkpointer.py)) | Finished the production database switch so plugging in a free Neon Postgres URL works immediately—no placeholder error anymore. | Validates non-empty `POSTGRES_URI`, lazily imports `langgraph.checkpoint.postgres.aio.AsyncPostgresSaver` (clear install error if optional driver isn't installed), and calls `await saver.setup()` for idempotent schema bootstrap on first cold start. |
| **Header Hygiene & Eval Pacing** ([`src/agents/graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/graph.py), [`tests/eval_runner.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/eval_runner.py)) | Told the AI never to copy ugly email metadata (`From:`, `Date:`) into answers, and added an optional pause between test queries so Groq's free rate limit doesn't choke. | Updated `_SYNTHESIS_SYSTEM_PROMPT` to exclude raw metadata headers (fixes `Q-017` `From: [EMAIL] \| Date:...` noise) and support `[DOC-101]` uploads explicitly. Added `--pace-sec` CLI flag (default `0.0`) to `eval_runner.py`. |
| **Portfolio Docs Sync** ([`README.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/README.md), [`phases.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/phases.md)) | Updated the front page and roadmap with every real verified score we measured. | Reflects live `DeBERTa-v3 ONNX int8`, `39.54ms` cache hit, Ragas `Faithfulness=1.000`, `ContextRecall=1.000`, `F1: 0.394 → 0.500`, and updated test suite count. |

### 15. Hardening #7 — Real Ragas v0.4.4 LLM-as-a-Judge Evaluation
| Component | Plain-English Change | Technical Decision & Why (incl. Rejected Alternatives) |
| :--- | :--- | :--- |
| **Ragas v0.4.4 + Groq Judge** ([`tests/eval_runner.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/eval_runner.py), [`pyproject.toml`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/pyproject.toml)) | Installed the real AI exam grader (`ragas`) and plugged it into our free Groq key—zero paid OpenAI key required. | Installed `ragas==0.4.4` via `--extra eval` and wired `LangchainLLMWrapper(ChatGroq(model=settings.primary_llm_model))` with `RunConfig(max_workers=2, max_retries=3, timeout=60)` so free-tier TPM backoffs retry cleanly. `Faithfulness`, `LLMContextRecall`, and `FactualCorrectness` require **no** OpenAI embeddings key. |
| **Real Measured Live Results** ([`docs/ablation-benchmarks.md`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/docs/ablation-benchmarks.md)) | Ran the **full live stack** (`ChromaDB` + `FastEmbed` + `FlashRank` + `DeBERTa-v3 ONNX` + `Groq qwen/qwen3.8-27b` + `Ragas`) on our 10-pair stratified `fast` set. | **`Faithfulness = 1.000`**, **`ContextRecall = 1.000`**, **`CitationRecall = 1.000`**, **`InjectionBlock = 1.000`**, **`PIILeaks = 0`**, **`FactualCorrectness (F1) = 0.394`**. Typical latency `618–2,383 ms` (`Q-046` blocked in `2.13 ms`; one `19.4s` outlier came from Groq free-tier `7,000 ITPM` retry backoff). |
| **Key Discovery & Fix (`F1: 0.394 → 0.500`)** | Proved with real experiments that checking individual sentences + multi-source unions stops false drops while still catching every lie. | (1) Multi-source union check (`845cf40`): `Q-016` jumped `0.0154 → 0.9508` (fake `0.0228`). (2) **Sentence-level premise fallback** inside [`src/guardrails/nli_verifier.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/nli_verifier.py) mitigates DeBERTa-v3-small whole-chunk attention dilution: rescued `Q-009` (`$18,500/month`) from **`0.1636 → 0.9780`** (fake `$95,000/month` still stripped at **`0.0008`**) and lifted live Ragas **`FactualCorrectness (F1)` from `0.394` → `0.500` (+27%)** while keeping **`Faithfulness = 1.000`** & **`ContextRecall = 1.000`**. |

### 14. Hardening #4 — Real Neural DeBERTa-v3 ONNX int8 NLI Verifier
| Component | Plain-English Change | Technical Decision & Why (incl. Rejected Alternatives) |
| :--- | :--- | :--- |
| **Direct ONNX `DebertaNLIScorer`** ([`src/guardrails/nli_verifier.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/guardrails/nli_verifier.py)) | Replaced the simple word-matching checker with a **real neural AI fact-checker** that catches subtle lies like changing `$18,500/month` to `$95,000/month` in ~20ms. | Rejected installing `sentence-transformers` + `PyTorch` (~2 GB install/RAM bloat). Instead uses the official `cross-encoder/nli-deberta-v3-small` **`onnx/model_quint8_avx2.onnx`** directly through already-installed `onnxruntime==1.32.0` + `tokenizers==0.21.4` (**zero new pip packages!**), reading `id2label` dynamically (`0=contradiction`, `1=entailment`, `2=neutral`). |
| **Auto-Wiring & `/health` Transparency** ([`src/agents/graph.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/agents/graph.py), [`src/main.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/main.py)) | Automatically turns on the real neural fact-checker (gate `>= 95%`) whenever weights are cached locally, and shows which engine is running right inside `/api/v1/health`. | Uses `local_files_only=True` during startup so offline containers never hang downloading weights (gracefully falls back to `TokenOverlapNLIScorer`). Preserves `app_env="test"` isolation so `pytest` stays deterministic and fast. |
| **Live Verification Results** | Real measured accuracy & speed on our laptop CPU. | `ENTAILED`: **`0.9881`** (`19.8ms`) · `CONTRADICTED`: **`0.9999` contra** (`20.7ms`) · `FABRICATED ($95k vs $18.5k)`: **`0.9982` contra** (`19.2ms`). |
| **Note on `Presidio` & `llm-guard`** | Intentionally deferred heavy spaCy/PyTorch downloads. | `PIIRedactor` (regex + Luhn + ticket-ID allowlist) and `PromptInjectionScanner` (7 multi-vector rules) already achieve `100%` block rate and `0` PII leaks on our 50-pair suite; installing full `presidio` + `llm-guard` (~1.5 GB extra RAM) is optional and left available via `--extra guardrails`. |

### 13. Hardening #3 — Live SSE Streaming, Real RRF Inspector & Live 3D ChromaDB Vectors
| Component | Plain-English Change | Technical Decision & Why (incl. Rejected Alternatives) |
| :--- | :--- | :--- |
| **Exact 3D PCA Projector** ([`src/retrieval/vectors.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/retrieval/vectors.py)) | Turns each document's 384-number fingerprint into real `(x, y, z)` dots so the 3D map shows actual similarity—not fake dots. | Uses centered **NumPy SVD (exact PCA)** normalized to `[-1, 1]` instead of `UMAP`/`t-SNE`/`scikit-learn` because `numpy` is already installed, runs in `<2ms` on small/medium corpora, and avoids ~200 MB of extra deps. Handles 0, 1, and 2-vector edge cases cleanly. |
| **Live Retrieval & Vector APIs** ([`src/main.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/main.py), [`src/api_schemas.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/src/api_schemas.py)) | Exposes the real search math and live 3D coordinates directly to our website. | Added `POST /api/v1/retrieval/search` (real `HybridRetriever.search()` timings + Dense/BM25/RRF/FlashRank scores) and `GET /api/v1/retrieval/vectors?query=...` (projects all ChromaDB chunks + live query vector into the **same** PCA subspace). Added `get_all_with_embeddings()` on `ChromaVectorStore`. |
| **Real SSE Streaming in Chat** ([`frontend/lib/api.ts`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/frontend/lib/api.ts), [`frontend/app/page.tsx`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/frontend/app/page.tsx)) | Answers now appear live word-by-word while showing each real step completing in real time. | Switched `Chat` from blocking `/query` to `POST /api/v1/query/stream` using **`fetch` + `ReadableStream` SSE parsing** (rejected browser `EventSource` because it only supports `GET` and cannot send JSON bodies or auth headers). Added `stream_result` event on the backend so final `guardrail_status`, `crag_metadata`, `citations`, and `latency_ms` arrive inside one stream with zero extra round-trips. |
| **Live RRF Inspector & 3D Cloud** ([`rrf-inspector.tsx`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/frontend/components/connectors/rrf-inspector.tsx), [`vector-space-3d.tsx`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/frontend/components/connectors/vector-space-3d.tsx)) | Replaced the dummy 12-dot map on `/connectors` with live ChromaDB vectors (including purple dots for any PDF/note you upload!) and a real RRF search table. | Supports projecting any typed query into real 3D space with dashed links to real FlashRank Top-K matches, plus graceful fallback preview if the backend is offline. |
| **Tests** ([`tests/test_retrieval_api.py`](file:///c:/Users/HP/Downloads/Agentic%20RAG%20System%20with%20Evaluation%20&%20Guardrails/tests/test_retrieval_api.py)) | Automated checks proving 3D math, RRF API, and vector cloud stay accurate forever. | Added 2 pytest tests covering PCA bounds/edge cases, `/retrieval/search`, and `/retrieval/vectors` with live query projection. |

---

## 📝 Living Log Policy
Whenever we make a new architectural trade-off or add a new module in upcoming phases (MCP Servers, LangGraph Agent, FastAPI, QLoRA Fine-Tuning, CI/CD, and Next.js 16 Frontend), we will append a concise entry here so this file always remains a complete, up-to-date record of the project.
