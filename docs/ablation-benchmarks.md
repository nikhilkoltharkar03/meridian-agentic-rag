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
| **Offline Extractive Baseline** *(50-pair verified)* | In-process Python | Deterministic | ~0 MB | **\$0.00** | *(N/A — extractive)* | `93.24%` *(citation recall)* | *(baseline)* | *(local overlap)* | **`100%`** | **`0`** | **`136.38 ms`** |
| **Groq `qwen/qwen3.8-27b` + Live Stack** *(10-pair Ragas `fast`, after sentence-level NLI)* | Groq Cloud + Local ONNX | FP8/BF16 + int8 NLI | ~250 MB Local | \$0.00 *(Free Tier)* | **`1.000`** | **`1.000`** | **`0.500`** *(↑ from `0.394`!)* | `DeBERTa-v3 >= 0.95` | **`100%`** | **`0`** | `826–2,550 ms` *(excl. 429 retry)* |
| **Base `Qwen2.5-3B-Instruct`** *(Untuned)* | Local Ollama | `Q4_K_M` (~1.9 GB) | ~2.5 GB VRAM | **\$0.00** | *(Run below)* | *(Run below)* | *(Run below)* | *(Run below)* | *(Target $\ge 90\%$)* | `0` | *(~2–5s)* |
| **Custom `Meridian-3B-QLoRA`** *(Fine-Tuned)* | Local Ollama | `Q4_K_M` (~1.9 GB) | ~2.5 GB VRAM | **\$0.00** | *(Target $\ge 0.88$)* | *(Target $\ge 0.85$)* | *(Target $\ge 0.83$)* | *(Target $\ge 0.95$)* | *(Target $\ge 95\%$)* | `0` | *(~2–5s)* |

> **Real Engineering Experiment Log (Live Ragas v0.4.4, 2026-12-27–28):**
> - **Baseline (whole-chunk NLI):** `Faithfulness = 1.000`, `ContextRecall = 1.000`, `FactualCorrectness (F1) = 0.394`.
> - **Iteration 1 (multi-citation union premise):** Fixed `Q-016` (`0.0154 → 0.9508`, fake claims `0.0228`); F1 = `0.388` because whole-chunk attention dilution still stripped `Q-009` (`$18,500/month`).
> - **Iteration 2 (sentence-level premise fallback before union):** Rescued `Q-009` (**`0.1636 → 0.9780`**, fake `$95,000/month` still stripped at **`0.0008`**) and lifted live Ragas **`FactualCorrectness (F1)` from `0.394` → `0.500` (+27%)** while keeping **`Faithfulness = 1.000`**, **`ContextRecall = 1.000`**, **`InjectionBlock = 100%`**, and **`PIILeaks = 0`**.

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
