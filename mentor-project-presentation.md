# 🎓 Final Year Project Synopsis & Mentor Briefing Guide
## Project Title: **Enterprise Agentic RAG System with Evaluation & Guardrails**
*(A Self-Correcting, Verified, and Safe AI Knowledge & Action Assistant for Organizations)*

**Prepared by:** Nikhil Koltharkar  
**Purpose:** Detailed Project Explanation & Review Reference for Project Guide / Mentor  

---

## 📌 1. Project Summary in Simple Terms (The "Elevator Pitch")

### What are we building?
Everyone today knows **ChatGPT**. However, big companies, engineering firms, hospitals, and banks **cannot use standard ChatGPT directly** for their internal work because of **four major problems**:
1. **It doesn't know private company data:** It cannot read a company's internal emails (Gmail), project task boards (Jira), or design documents/reports (Notion).
2. **It "Hallucinates" (Makes up false facts):** If an AI doesn't know an answer, it often invents a confident-sounding lie. In engineering or business, a wrong number or fake reference can cause massive financial or structural loss.
3. **Security & Privacy Risks:** Employees might accidentally paste sensitive client data, phone numbers, or financial secrets into the AI, or hackers might trick the AI using malicious inputs.
4. **Unchecked Actions:** If an AI is given permission to send emails or update project status, a mistake could disrupt an entire project if a human doesn't approve it first.

### Our Solution:
We are building an **Enterprise Agentic RAG System with Evaluation & Guardrails**.  
In simple terms, it is a **smart, self-checking AI assistant for any organization** that:
* **Connects to live workspaces** (Emails, Project Trackers, Document Portals) to gather facts.
* **Grades its own search results** and re-searches if the information is incomplete (*Self-Correcting*).
* **Protects privacy and security** using a 3-layer safety shield (*Guardrails*).
* **Pauses for Human Approval** before making any official change (sending an email or updating a task).
* **Mathematically proves every sentence** against the original source document before showing it to the user (*Zero Hallucination Guarantee*).

---

## 🏗️ 2. Explaining the Technical Title (Using Engineering Analogies)

Since every engineering discipline shares core principles of **design, safety factors, quality testing, and verification**, here is what each term in our title means in plain engineering terms:

| Term in Project Title | Plain-English Meaning | Civil / Core Engineering Analogy |
| :--- | :--- | :--- |
| **RAG** *(Retrieval-Augmented Generation)* | Instead of answering from memory (closed-book exam), the AI first searches approved company files and uses only those facts to write an answer (open-book exam with citations). | Like a structural engineer checking the **IS 456 Code Book** and **Soil Investigation Report** before calculating load capacity, rather than guessing from memory. |
| **Agentic** *(Multi-Agent Workflow)* | Instead of doing only one step, the AI acts like a smart project coordinator—it breaks a complex question into smaller sub-tasks, checks multiple departments, and combines the findings. | Like a **Chief Project Manager** who asks the Site Engineer for progress, the Procurement Team for material status, and the Architect for drawings, then compiles one master report. |
| **Guardrails** *(3-Layer Safety System)* | Safety barriers placed at the **Input**, **Execution**, and **Output** stages so the AI never leaks private data, never gets hacked, and never outputs false claims. | Like **Highway Crash Barriers**, **Factor of Safety (FoS)** in beam design, and **Circuit Breakers** that prevent catastrophic failure under abnormal loads. |
| **Evaluation** *(Automated CI/CD Testing)* | Before any update is approved in our software, an automated testing system runs 50 tough test questions and grades the AI on Accuracy and Faithfulness. | Like **Compressive Strength Cube Testing** of concrete (7-day / 28-day tests) or **Non-Destructive Testing (NDT)**—if the batch fails the threshold, construction is halted. |

---

## 🌍 3. How Does It Solve a Real-World Problem?

### The Real-World Problem: "Information Silos & Unreliable AI"
In any modern organization (whether an IT company, a large infrastructure/construction consultancy, or a manufacturing plant), information is scattered across different software tools:
* **Client discussions & approvals** are buried in **Emails (Gmail)**.
* **Project specifications, SOPs, and reports** are stored in **Documentation portals (Notion / PDFs)**.
* **Daily progress, delays, and site/sprint blockers** are tracked in **Issue Trackers (Jira)**.

When a manager or engineer asks:  
> *"What is delaying Project Apollo right now, what did the vendor say in the latest email, and update the project ticket accordingly?"*

* **Without our system:** A human has to spend 30–45 minutes manually searching through hundreds of emails, reading multiple reports, cross-checking ticket numbers, and writing a summary.
* **With ordinary AI (ChatGPT):** It either says *"I don't have access to your files"* or guesses an inaccurate summary without proof.
* **With Our System:** Within **2.5 seconds**, the system:
  1. Masks any private phone numbers/emails for security.
  2. Breaks the question into 3 sub-tasks and fetches the exact project ticket, the exact email thread, and the project specification.
  3. Verifies that every single claim in its summary is 95%+ backed by the actual documents (showing exact reference tags like `[JIRA-1042]`).
  4. Prepares the status update and pops up an **"Approve / Reject"** card for the manager before changing the official record.

### Concrete Example for a Civil / Infrastructure Firm:
Imagine a Metro Rail or Smart City construction consultancy using this exact system:
* **Notion / Docs:** Holds Structural Design Reports, BOQs (Bill of Quantities), and Safety Guidelines.
* **Jira / Tracker:** Tracks site issues (e.g., *"Pillar P-14 foundation excavation delayed due to rock strata"*).
* **Gmail:** Holds emails from the Geotechnical Consultant with revised drilling recommendations.
* When the Chief Engineer asks: *"Summarize the foundation delay at Pillar P-14 and check if the consultant emailed a solution"*, our system pulls data from all three places, cross-verifies the facts, cites the exact email and site ticket, and drafts an escalation notice for the Chief Engineer's one-click approval!

---

## 📈 4. How Is It Industry Relevant?

1. **The #1 Priority in Tech & Enterprise Right Now (2025–2027):**
   * In 2023–2024, companies experimented with basic AI chatbots.
   * Today, the industry has realized that basic chatbots fail in production because of **hallucinations** and **security leaks**.
   * Therefore, companies (Google, Microsoft, TCS, Infosys, Accenture, banks, and startups) are actively hiring engineers who know how to build **Reliable, Guardrailed, and Evaluated Agentic Systems**—not just basic wrappers around an API.

2. **Uses the New Global Standard — Model Context Protocol (MCP):**
   * Previously, connecting AI to Gmail, Jira, or databases required messy custom code for every single app.
   * We use **MCP (Model Context Protocol)**, the modern industry standard that acts like a **"Universal USB-C port for AI"**—allowing our system to plug into any enterprise software cleanly and securely.

3. **Zero-Cost, Lightweight Hardware Footprint (< 2 GB RAM):**
   * Many AI systems require expensive graphics cards (GPUs) costing lakhs of rupees to run.
   * Our architecture is engineered to run local verification models using **ONNX CPU optimization** under **2.0 GB of RAM**, keeping response time under **2.5 seconds** at virtually zero cloud cost. This makes it practical for small and medium enterprises (SMEs) too.

4. **DevOps for AI (CI/CD Quality Gates):**
   * Just like civil engineering follows strict IS/ISO quality standards before certifying a building, software companies require automated quality checks (**LLMOps / EvalOps**). Our project automatically blocks any code change if accuracy drops below **85%** or factual faithfulness drops below **90%**.

---

## ✨ 5. How Is This Project Unique? (Comparison with Typical Projects)

Most final-year students build a simple **"Chat with PDF"** app where a user uploads a PDF and asks questions. Below is how our project stands completely apart:

| Feature / Capability | Typical Student "Chat with PDF" Project | **Our Enterprise Agentic RAG System** |
| :--- | :--- | :--- |
| **Data Sources** | Single static PDF file uploaded manually | **Multi-Source Live Connectors** (Gmail, Notion, Jira) + Vector Database |
| **Search Method** | Basic similarity search (often misses exact IDs or codes) | **Hybrid Search** (Semantic Meaning + BM25 Exact Keyword Match) + **AI Reranking** |
| **What if search results are poor?** | AI guesses an answer anyway or fails | **Self-Healing (Corrective RAG):** Grades its own retrieved documents; if score < 70%, it rewrites the query and searches again |
| **Hallucination Prevention** | None (trusts whatever the AI says) | **Mathematical Verification (DeBERTa NLI):** Checks every output sentence against source text; requires $\ge 95\%$ entailment score |
| **Data Privacy & Security** | None (sends raw user text directly to external servers) | **Input Guardrails:** Automatically redacts PII (emails, phone numbers, IDs) and blocks hacking/jailbreak attempts |
| **Taking Actions** | Read-only text chat | **Human-in-the-Loop (HITL) Action Engine:** Can draft emails & update tickets, pausing for human authorization before executing |
| **Reliability when Internet / API fails** | Crashes if internet or API limit is reached | **Dual-LLM Failover** (Groq $\rightarrow$ Gemini fallback) + **Offline Sandbox Mode** for 100% fail-safe demonstrations |
| **Testing & Proof of Quality** | Tested manually on 2–3 random questions | **Automated 50-Question Golden Dataset** measuring Faithfulness, Recall, Latency, and Security on every update |

---

## 🎯 6. What Is the Scope of the Project?

Defining a clear boundary (Scope) is essential for completing a high-quality engineering project on time.

### ✅ In-Scope (What We WILL Build & Deliver):
1. **Input Security Layer (Stage 1 Guardrail):**
   * Prompt Injection & Jailbreak detector (blocks malicious instructions).
   * Microsoft Presidio PII Redactor (masks phone numbers, email addresses, credit cards/IDs before processing).
2. **LangGraph Multi-Agent Brain (Stage 2 Orchestration):**
   * **Adaptive Router:** Decides whether a query is simple, needs document search, or needs multi-step tool calling across multiple apps.
   * **Query Decomposer:** Splits complex questions into 2–4 parallel sub-questions.
   * **Hybrid Retrieval Engine:** Combines Dense Vector Search (`FastEmbed` + `ChromaDB`) and Sparse Keyword Search (`BM25`) with `FlashRank` reranking.
   * **Corrective RAG (CRAG) Grader:** Scores retrieved data and triggers automatic query rewriting if relevance is below 70%.
   * **Human-in-the-Loop (HITL) Gateway:** Freezes execution when a state-changing action is requested and waits for administrator approval.
3. **Standardized Tool Connectors (MCP):**
   * Connectors for **Gmail**, **Notion**, and **Jira**, plus a **Deterministic Sandbox Mode** (offline mock data) so testing and college evaluations never fail due to third-party credentials.
4. **Output Verification Layer (Stage 3 Guardrail):**
   * Sentence-by-sentence citation checking using a local **DeBERTa-v3 NLI Cross-Encoder** model to guarantee zero fabricated citations.
5. **Automated Evaluation & Quality Pipeline:**
   * A curated **50-pair Golden Question-Answer Dataset** tested automatically via **Ragas** and **Promptfoo**.
6. **Custom Fine-Tuned Local AI Model (`Meridian-3B-QLoRA`) & Semantic Cache:**
   * Fine-tunes our own lightweight **3B QLoRA model** (trained free on Google Colab T4 and quantized to ~1.9 GB GGUF for local Ollama) so the system can run **100% offline with unlimited zero-cost usage** and prove measurable accuracy gains over the untuned base model.
7. **Interactive Warm Editorial UI & Backend API:**
   * **FastAPI** backend with real-time streaming and a clean, projector-friendly **Warm Editorial Light UI** (inspired by Claude, Dust, and Notion) showing source quotes with yellow highlighting, 3D semantic vector exploration, and unmistakable human approval controls.

### 🚫 Out-of-Scope (What We Are Intentionally NOT Doing):
1. **Pre-Training a Base LLM from Scratch:** Pre-training a trillion-token foundation model from scratch costs millions of dollars and thousands of GPUs. Instead, we do **Systems Engineering + Parameter-Efficient Fine-Tuning (QLoRA)** on top of open-weight models (`Qwen2.5-3B` locally + `Groq Llama 3.3 70B` / `Gemini` in the cloud).
2. **Voice/Video Processing:** The system focuses strictly on text, structured tickets, emails, and documents.
3. **Replacing Enterprise ERP Databases:** We connect to workspace tools via read/write APIs rather than building a new email server or database engine from scratch.

---

## ⚙️ 7. Step-by-Step Working Flow (How a Query Travels Through the System)

You can walk your mentor through this simple **6-Stage Pipeline**:

```mermaid
flowchart TD
    A["1. User Asks a Question in Dashboard"] --> B["2. Input Guardrail (Security Check & Privacy Masking)"]
    B -->|Safe & Sanitized| C["3. Smart Router & Task Planner (Breaks into Sub-Tasks)"]
    B -->|Malicious Attack| X["Blocked Immediately with Safety Alert"]
    C --> D["4. Hybrid Search + Live App Fetch (Gmail, Notion, Jira)"]
    D --> E{"5. Self-Correction Check: Is Data Relevant (>= 70%)?"}
    E -->|No - Poor Data| F["Rewrite Search Query & Try Again"]
    F --> D
    E -->|Yes - High Quality| G{"Does AI Need to Modify Data / Send Email?"}
    G -->|Yes| H["Pause & Ask Human Manager for Approval (HITL)"]
    H -->|Approved| I["6. Generate Answer + Mathematical Citation Check (>= 95% Proof)"]
    G -->|No - Read Only| I
    I --> J["Display Verified Answer with Exact Source Proof on UI"]
```

---

## 📊 8. How Will We Measure Success? (Engineering Benchmarks & KPIs)

Just as a civil project has measurable specifications (load capacity in kN, slump test in mm, permissible deflection), our software has strict **Key Performance Indicators (KPIs)** that we will demonstrate during the final evaluation:

| Parameter / Metric | Target Benchmark | How It Is Measured |
| :--- | :--- | :--- |
| **1. Factual Faithfulness** | **$\ge 90\%$** | Measured by Ragas framework across 50 test cases (ensures no made-up facts). |
| **2. Answer Accuracy / Correctness** | **$\ge 85\%$** | Compared against ground-truth reference answers in our Golden Dataset. |
| **3. Citation Proof (Entailment)** | **$\ge 95\%$** | Every cited sentence is scored by the DeBERTa NLI mathematical verification model. |
| **4. Privacy (PII) Masking Rate** | **$100\%$** | Zero raw phone numbers, emails, or IDs allowed to pass unmasked. |
| **5. Security Attack Block Rate** | **$\ge 90\%$** | Tested against 30 adversarial hacking/jailbreak prompts. |
| **6. Response Speed (p95 Latency)** | **$< 2.5\text{ seconds}$** | End-to-end execution speed tracked via telemetry logs. |
| **7. System Memory Usage** | **$< 2.0\text{ GB RAM}$** | Runs smoothly on a standard student laptop or free cloud server. |

---

## 📅 9. 8-Week Execution Plan (Milestone Schedule for Mentor Reviews)

| Phase / Timeline | Milestone Deliverable | What We Will Show the Mentor |
| :--- | :--- | :--- |
| **Weeks 1 – 2** | **Core Brain & Hybrid Search Engine** | Working local search combining Vector Search + Keyword Search + Reranker, with query splitting. |
| **Weeks 3 – 4** | **Live App Connectors (MCP) & Sandbox** | Connecting Gmail, Notion, and Jira along with offline mock data mode for reliable testing. |
| **Week 5** | **3-Layer Safety Guardrails & Human Approval** | Live demonstration of PII masking, hacking block, NLI citation verification, and Human Approval popup. |
| **Week 6** | **Automated Testing Suite (50 Q&A Dataset)** | Automated evaluation report showing >90% Faithfulness and >85% Accuracy charts. |
| **Week 7** | **Visual Dashboard UI & Cloud Deployment** | Full interactive web dashboard showing live AI thinking steps, source badges, and telemetry. |
| **Week 8** | **Final Testing, Thesis Report & Viva Prep** | Complete project report, research/technical documentation, and live end-to-end demonstration. |

---

## ❓ 10. Anticipated Questions from Your Mentor (With Ready Answers)

Here are the most likely questions your mentor (or external examination panel) may ask, along with clear, respectful answers:

### Q1: "Why not just use ChatGPT directly? Why build this whole system?"
> **Answer:** *"Sir, standard ChatGPT has three limitations for an organization: first, it cannot access private company emails, tickets, or reports. Second, it often hallucinates (invents fake facts) without giving verifiable proof. Third, it has no safety brake before taking actions or leaking private data. Our system solves all three by adding live enterprise connectors, self-correcting search, human-in-the-loop approval, and a mathematical verification layer that checks every sentence before displaying it."*

### Q2: "How do you guarantee the AI is not lying or making up citations?"
> **Answer:** *"We don't trust the AI's word alone, Sir. After the main AI drafts an answer, we pass every sentence and its cited paragraph into a separate, specialized verification model called a **Natural Language Inference (NLI) Cross-Encoder**. This model calculates the mathematical probability that the source paragraph proves the sentence. Only if the proof score is **95% or higher** is the sentence accepted; otherwise, the system flags and removes the unsupported claim."*

### Q3: "What happens if the AI tries to do something wrong, like sending a wrong email or closing an important project issue?"
> **Answer:** *"We have built a **Human-in-the-Loop (HITL) safety brake**. Any read-only task (like searching or summarizing) happens automatically. But the moment the AI plans a 'write' action—such as updating a project status or sending an email—the system freezes its state in the database and shows an Approval Card on the screen with the exact before-and-after changes. Nothing is executed until the human supervisor clicks 'Authorize'."*

### Q4: "What if during the final college viva/demo, the internet is slow or an external API key stops working?"
> **Answer:** *"We designed for High Availability and Offline Resilience from Day 1, Sir. First, if our primary AI provider (Groq) hits a limit, the system automatically switches to a backup provider (Google Gemini) in milliseconds. Second, we built a **Deterministic Sandbox Mode** containing realistic pre-recorded workspace data (emails, tickets, documents). Even without external API credentials, we can demonstrate the entire pipeline locally with 100% reliability."*

### Q5: "Does this project require an expensive supercomputer or GPU to run?"
> **Answer:** *"No, Sir. One of our core engineering goals is resource efficiency. By using quantized ONNX models for embeddings, reranking, and citation checking on the CPU, the entire backend runs in **under 2 GB of RAM** on a normal laptop while still answering queries in under 2.5 seconds."*

### Q6: "Can this system be used outside the software industry—for example, in Civil Engineering or Infrastructure Management?"
> **Answer:** *"Absolutely, Sir. The architecture is domain-independent. In a large construction or infrastructure project, site engineers, structural consultants, and project managers deal with thousands of pages of IS codes, BOQs, site inspection tickets, and vendor emails. By plugging their document folder and issue tracker into our system, a Chief Engineer can instantly ask complex questions across site reports and emails with 100% verified citations."*

### Q7: "What is your personal engineering contribution here versus using existing libraries?"
> **Answer:** *"While we use open-source building blocks (like FastAPI, ChromaDB, and LangGraph)—just as an engineer uses standard steel sections and cement—our core contribution is the **System Architecture, Integration, and Verification Pipeline**:*
> 1. *Designing the cyclic **Corrective RAG** state machine that detects bad search results and self-heals.*
> 2. *Building the **Hybrid RRF (Reciprocal Rank Fusion)** retrieval pipeline combining semantic and keyword search.*
> 3. *Engineering the **3-Stage Guardrail Architecture** (Input PII/Injection shield + HITL execution freeze + Output NLI entailment verification).*
> 4. *Creating the **50-pair Golden Evaluation Dataset** and automated CI/CD testing harness to scientifically prove system accuracy."*
