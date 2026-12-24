# 🛠️ Developer Setup & Quickstart Guide (`SETUP.md`)

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Author:** Nikhil Koltharkar  

---

## 📋 1. Prerequisites

Ensure the following tools are installed on your machine:
* **Python:** `3.11+` (Recommended: `3.12`)
* **Package Manager:** [`uv`](https://docs.astral.sh/uv/) (10–50x faster than `pip`) or standard `pip` + `venv`
* **Node.js:** `20.x LTS+` (for the Next.js 16 frontend and Promptfoo CLI)
* **Docker & Docker Compose:** (Optional, for containerized execution)

---

## ⚡ 2. 5-Minute Local Setup (Backend + Sandbox Mode)

Even without paid cloud credentials, the entire system runs out-of-the-box using **Deterministic Sandbox Mode (`MCP_SANDBOX_MODE=true`)** and free-tier API keys from **Groq** and **Google AI Studio**.

### Step 1: Configure Environment Variables
```powershell
Copy-Item .env.example .env
```
Open `.env` and paste your free API keys:
* **`GROQ_API_KEY`** — Get a free key at [console.groq.com](https://console.groq.com)
* **`GOOGLE_API_KEY`** — Get a free key at [aistudio.google.com](https://aistudio.google.com)

### Step 2: Create Virtual Environment & Install Dependencies
**Option A — Using `uv` (Recommended):**
```powershell
uv venv --python 3.12
.venv\Scripts\activate
uv pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

**Option B — Using standard `venv` & `pip`:**
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

### Step 3: Seed ChromaDB Vector Store with Sandbox Fixtures
```powershell
python -m src.retrieval.seed_index
```
*This indexes the mock Jira issues, Gmail threads, and Notion design docs into `./data/chroma_db` using `FastEmbed (BAAI/bge-small-en-v1.5)`.*

### Step 4: Start the FastAPI Gateway
```powershell
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```
* **API Health Check:** [http://localhost:8000/api/v1/health](http://localhost:8000/api/v1/health)
* **Interactive Swagger Docs:** [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🎨 3. Starting the Next.js 16 Frontend UI

In a second terminal window:
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open **[http://localhost:3000](http://localhost:3000)** in your browser to interact with the 3-Tab Workspace (`1. Ask & Act`, `2. Safety Shield`, `3. Accuracy Report`).

---

## 🧪 4. Running Tests, Linting & CI/CD Evaluation Gates

### 4.1 Unit & Integration Tests (Offline Deterministic)
```powershell
pytest tests/ -v --cov=src
```

### 4.2 Code Formatting & Linting
```powershell
ruff check src/ tests/
ruff format --check src/ tests/
```

### 4.3 Run the 50-Pair Golden Dataset Evaluation Suite
```powershell
python -m tests.eval_runner --dataset data/eval_dataset.json
```
**Quality Gate Pass Criteria:**
* **Ragas Faithfulness:** $\ge 0.90$
* **Ragas / Promptfoo Answer Correctness:** $\ge 0.85$
* **Ragas Context Recall:** $\ge 0.85$
* **LLM Guard Injection Block Rate:** $\ge 90\%$
* **Microsoft Presidio PII Redaction Rate:** $100\%$

---

## 🐳 5. Running with Docker Compose (Single Command)

```powershell
docker compose up --build
```
* **Container RAM Limit:** Enforced at `< 2.0 GB` in `docker-compose.yml` to verify lightweight CPU execution.
