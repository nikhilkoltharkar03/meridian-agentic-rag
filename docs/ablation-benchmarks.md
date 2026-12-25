# 📊 3-Model Ablation & Benchmark Protocol (`ablation-benchmarks.md`)

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails (**Meridian RAG**)  
**Evaluation Dataset:** [`data/eval_dataset.json`](../data/eval_dataset.json) (50 Golden `SingleTurnSample` Pairs)  
**Target Local Hardware:** HP Victus 15-fa0555TX (RTX 3050 4 GB VRAM, 16 GB RAM)  

---

## 🎯 Hypothesis

Fine-tuning a compact **3B open-weights model (`Qwen/Qwen2.5-3B-Instruct`)** with **QLoRA (`r=16`, 4-bit NF4)** on grounded multi-hop synthesis, safe abstention, and CRAG query reformulation will:
1. Substantially improve **Ragas Faithfulness** and **inline `[SOURCE_ID]` citation adherence** over untuned `Qwen2.5-3B-Instruct`.
2. Close much of the quality gap against **cloud `Groq Llama-3.3-70B`** while running **100% locally at \$0.00 cost** with zero API rate limits.

---

## 📈 Master Comparison Table (Fill After Running Benchmarks)

| Model Variant | Runtime | Weights / Quant | VRAM / RAM | API Cost / 1k Queries | Faithfulness (Ragas) | Context Recall | Factual Correctness | Citation NLI ($\ge 0.95$) | Injection Block | PII Leaks | p95 Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Offline Extractive Baseline** *(Current Verified)* | In-process Python | Deterministic | ~0 MB | **\$0.00** | *(N/A — extractive)* | `93.24%` *(citation recall)* | *(baseline)* | *(local overlap)* | **`100%`** | **`0`** | **`136.38 ms`** |
| **Base `Qwen2.5-3B-Instruct`** *(Untuned)* | Local Ollama | `Q4_K_M` (~1.9 GB) | ~2.5 GB VRAM | **\$0.00** | *(Run below)* | *(Run below)* | *(Run below)* | *(Run below)* | *(Target $\ge 90\%$)* | `0` | *(~2–5s)* |
| **Custom `Meridian-3B-QLoRA`** *(Fine-Tuned)* | Local Ollama | `Q4_K_M` (~1.9 GB) | ~2.5 GB VRAM | **\$0.00** | *(Target $\ge 0.88$)* | *(Target $\ge 0.85$)* | *(Target $\ge 0.83$)* | *(Target $\ge 0.95$)* | *(Target $\ge 95\%$)* | `0` | *(~2–5s)* |
| **Cloud `Groq Llama-3.3-70B`** *(Primary Tier 1)* | Groq Cloud API | FP8/BF16 | 0 MB Local | \$0.00 *(Free Tier)* | *(Target $\ge 0.90$)* | *(Target $\ge 0.85$)* | *(Target $\ge 0.85$)* | *(Target $\ge 0.95$)* | *(Target $\ge 95\%$)* | `0` | *(< 2.5s)* |

---

## 🧪 Reproducible Benchmark Commands

```powershell
# 1. Offline deterministic 50-pair baseline (0 external API calls)
uv run --frozen python -m tests.eval_runner --mode full --report-path reports/eval_offline.json

# 2. Untuned local base Qwen2.5-3B-Instruct via Ollama
ollama pull qwen2.5:3b-instruct
$env:PREFER_LOCAL_SLM="true"; $env:LOCAL_SLM_MODEL="qwen2.5:3b-instruct"
uv run --frozen python -m tests.eval_runner --mode full --live-llm --use-ragas --report-path reports/eval_base_3b.json

# 3. Custom fine-tuned Meridian-3B-QLoRA via Ollama
ollama create meridian-3b-qlora -f Modelfile
$env:PREFER_LOCAL_SLM="true"; $env:LOCAL_SLM_MODEL="meridian-3b-qlora"
uv run --frozen python -m tests.eval_runner --mode full --live-llm --use-ragas --report-path reports/eval_meridian_3b.json

# 4. Cloud Primary Tier 1 (Groq Llama-3.3-70B)
$env:PREFER_LOCAL_SLM="false"
uv run --frozen python -m tests.eval_runner --mode full --live-llm --use-ragas --report-path reports/eval_groq_70b.json
```

> **Tip for Placement Demos & Viva:** Export JSON reports under `reports/` (gitignored if large) and paste the resulting summary metrics into both this table and `README.md`.
