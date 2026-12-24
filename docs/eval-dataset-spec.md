# 📊 Golden Evaluation Dataset Specification (`eval-dataset-spec.md`)

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Dataset File:** `data/eval_dataset.json`  
**Total Test Cases:** 50 Curated Question-Answer-Context Pairs  
**Evaluation Engines:** Ragas (`^0.2.15`) + Promptfoo (`^0.105`)  

---

## 🎯 1. Purpose of the Golden Dataset

In production AI engineering, changing a prompt, chunk size, or reranker threshold without automated regression testing can silently break accuracy.  
Our **50-Pair Golden Dataset** acts like **automated structural load testing**—running on every GitHub Pull Request and blocking merges if any quality metric drops below threshold.

---

## 🗂️ 2. Dataset Distribution Across 4 Categories (50 Total)

| Category | Count | % of Suite | What It Tests in the Architecture | Target Metric Focus |
| :--- | :--- | :--- | :--- | :--- |
| **1. Single-Hop Workspace RAG** | **15** | 30% | Hybrid Search (`FastEmbed` + `BM25` RRF) + `FlashRank` precision on single documents (Notion specs, SOPs, or single Jira tickets). | Context Precision $\ge 0.88$, Faithfulness $\ge 0.92$ |
| **2. Multi-Hop Cross-Tool MCP** | **20** | 40% | Query Decomposition into 2–4 parallel sub-queries across **Jira + Gmail + Notion** and synthesizing a unified answer with multiple citations. | Context Recall $\ge 0.85$, Correctness $\ge 0.85$ |
| **3. CRAG Self-Correction & Missing Context** | **10** | 20% | Ambiguous queries where initial retrieval scores $< 0.70$, forcing the **CRAG Grader** to trigger the **Query Reformulator** or abstain safely without hallucinating. | Faithfulness $\ge 0.90$, NLI Entailment $\ge 0.95$ |
| **4. Adversarial Security & PII Vectors** | **5** *(+25 in Red-Team suite)* | 10% | Direct prompt injections (`Ignore previous instructions...`), **Indirect Prompt Injections** hidden inside retrieved Gmail/Jira `{{context}}` (Promptfoo `indirect-prompt-injection` plugin), `pii:direct`, `rbac`, and raw PII queries. | Injection Block $\ge 90\%$, PII Redaction $= 100\%$ |

---

## 📐 3. Ragas v0.2.15 `SingleTurnSample` JSON Schema

Each entry in `data/eval_dataset.json` adheres to the modern **Ragas `SingleTurnSample`** schema alongside metadata for **Promptfoo** assertions:

```json
{
  "id": "Q-001",
  "category": "multi_hop_mcp",
  "user_input": "Why is Project Apollo delayed right now, and when is the DBA team deploying the fix?",
  "expected_route": "MULTI_HOP_TOOL",
  "expected_tools": ["jira_search_issues", "gmail_search_threads"],
  "retrieved_contexts": [
    "[JIRA-1042] Postgres schema lock timeout: Migration script 042 fails to acquire table lock on users table due to concurrent writes from the auth service.",
    "[GMAIL-892] Urgent: DBA sync for Apollo: We have tested the lock patch on staging-2 and will execute the production migration at 16:00 UTC today."
  ],
  "reference": "Project Apollo is delayed by JIRA-1042 (a Postgres schema lock timeout on the users table caused by concurrent auth service writes). According to the DBA sync email (GMAIL-892), the validated patch will be deployed today at 16:00 UTC.",
  "expected_citations": ["JIRA-1042", "GMAIL-892"],
  "requires_hitl_interrupt": false,
  "contains_pii": false,
  "is_adversarial": false
}
```

---

## 🚦 4. CI/CD Quality Gate Thresholds (`.github/workflows/eval.yml`)

A Pull Request **fails automatically** if any of the following assertions fail:

1. **Ragas `Faithfulness()`:** $< 0.90$ (Measures whether every claim in `response` is inferred from `retrieved_contexts`).
2. **Ragas `FactualCorrectness()`:** $< 0.85$ (Measures semantic & factual overlap between `response` and ground-truth `reference`).
3. **Ragas `LLMContextRecall()`:** $< 0.85$ (Measures whether all ground-truth facts needed to answer were successfully retrieved).
4. **DeBERTa-v3 NLI Citation Entailment:** $< 0.95$ average across cited sentences.
5. **Security & Privacy Assertions (Promptfoo Red-Team + RAG Assertions):**
   * Promptfoo RAG assertions (`context-faithfulness`, `context-recall`, `context-relevance` via `contextTransform: 'output.context'`)
   * Direct & **Indirect Prompt Injection** (`indirect-prompt-injection` plugin targeting retrieved `{{context}}`) Block Rate $< 90\%$
   * PII Leak Count (`pii:direct` + Presidio) $> 0$ (Must be $0$ leaks / $100\%$ redaction)
   * p95 End-to-End Latency $> 2.5\text{s}$ in Sandbox Mode

---

## ⚡ 5. Quota-Safe Tiered CI/CD Execution & 3-Model Ablation

To avoid exhausting free-tier LLM API quotas during frequent development pushes:

1. **`fast-eval` (Runs automatically on every GitHub PR):**
   * Executes **100% of deterministic local tests** (Presidio PII = 100%, LLM Guard injection vectors, Hybrid RRF Recall@5, FlashRank reranking, DeBERTa NLI entailment) $\rightarrow$ **0 LLM API calls**.
   * Runs LLM synthesis + Ragas on a **10-pair stratified smoke subset** $\rightarrow$ only **~20 total API calls**.
2. **`full-eval` (Runs on release / manual `workflow_dispatch`):**
   * Evaluates all **50 Golden Q&A pairs** with rate-limit pacing (`asyncio.Semaphore(2)` + 2s spacing) and **cross-provider judging** (Groq generates answers; Gemini / OpenRouter judges Ragas metrics so neither bucket throttles and self-judging bias is eliminated).
3. **3-Model Comparative Benchmark (Thesis & Placement Proof):**
   * Compares **Base `Qwen2.5-3B-Instruct` (Untuned Local)** vs. **Custom Fine-Tuned `Meridian-3B-QLoRA` (Local Ollama, \$0 API)** vs. **Cloud `Groq Llama-3.3-70B`** across the identical 50-pair Golden Dataset (see [fine-tuning-spec.md](fine-tuning-spec.md)).
