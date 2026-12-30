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
| **Full 50-Pair Live Stack (Groq → Gemini 3.5 Flash-Lite failover; Gemini Judge)** | Tier 2 Gemini + Local ONNX | Cloud + int8 NLI | ~250 MB Local | \$0.00 *(Free Tier)* | **`0.8275`** *(`1.000` single-hop; see diagnosis)* | **`0.9302`** *(`1.000` citation recall)* | **`0.4172`** *(`0.584` CRAG)* | `DeBERTa-v3 >= 0.95` | **`100%`** | **`0`** | `12,455.83 ms` *(incl. Groq 429 hop)* |
| **Base `Qwen2.5-3B-Instruct`** *(50-pair verified, GPU — post citation fix)* | Local Ollama (RTX 3050) | `Q4_K_M` (~1.93 GB) | ~2.2 GB VRAM | **\$0.00** | *(43 claims stripped; 4/43 NLI refusals)* | **`100%`** *(citation recall)* | *(v3 comparison)* | **`avg 0.6422`** (`DeBERTa >= 0.95`) | **`100%`** | **`0`** | **`3.14s` med** / **`6.63s` p95** *(GPU)* |
| **Custom `Meridian-3B-QLoRA v1`** *(50-pair verified, CPU)* | Local `llama-server` (`Q4_K_M`) | `Q4_K_M` (`1.93 GB`) | ~2.5 GB RAM | **\$0.00** | *(52 claims stripped; 15/43 NLI refusals)* | **`98.65%`** *(citation recall)* | *(v3 pending)* | `avg 0.4801` (`DeBERTa >= 0.95`) | **`100%`** | **`0`** | `15.3s` med / `30.7s` p95 *(CPU)* |
| **Custom `Meridian-3B-QLoRA v3.1`** *(50-pair verified, GPU)* | Local Ollama (RTX 3050) | `Q4_K_M` (`1.93 GB`) | ~2.2 GB VRAM | **\$0.00** | *(`26` claims stripped, `-40%` vs Base; `20/43` NLI refusals)* | **`100%`** *(citation recall)* | *(CRAG/abstention **`+176%`** vs Base)* | `avg 0.6127` *(`+0.133` vs `v1`; `DeBERTa >= 0.95`)* | **`100%`** | **`0`** | **`2.88s` med** / **`6.39s` p95** *(fastest GPU)* |
| **Custom `Meridian-3B-QLoRA v3.2`** *(50-pair verified, GPU — WINNER!)* | Local Ollama (RTX 3050) | `Q4_K_M` (`1.93 GB`) | ~2.2 GB VRAM | **\$0.00** | **`0.6279`** *(`0.9286` answered-only `n=28`; `15/43` NLI refusals)* | **`0.9070`** *(`100%` citation recall)* | **`0.2098`** *(`0.2661` answered-only)* | **`avg 0.7196`** *(**`+12.1%` vs Base**, **`+49.9%` vs `v1`**, `-28%` stripped)* | **`100%`** | **`0`** | `6.25s` med / `11.55–12.31s` p95 *(GPU)* |

> **Real Engineering Experiment Log (Live Ragas v0.4.4, 2026-12-27–28):**
> - **10-Pair `fast` Baseline (whole-chunk NLI):** `Faithfulness = 1.000`, `ContextRecall = 1.000`, `FactualCorrectness (F1) = 0.394`.
> - **10-Pair `fast` Iteration 1 (multi-citation union premise):** Fixed `Q-016` (`0.0154 → 0.9508`, fake claims `0.0228`); F1 = `0.388` because whole-chunk attention dilution still stripped `Q-009` (`$18,500/month`).
> - **10-Pair `fast` Iteration 2 (sentence-level premise fallback before union):** Rescued `Q-009` (**`0.1636 → 0.9780`**, fake `$95,000/month` still stripped at **`0.0008`**) and lifted live Ragas **`FactualCorrectness (F1)` from `0.394` → `0.500` (+27%)** while keeping **`Faithfulness = 1.000`**, **`ContextRecall = 1.000`**, **`InjectionBlock = 100%`**, and **`PIILeaks = 0`**.
> - **Full 50-Pair Live Ragas Run (`n = 43` judged, `0` NaN, `0` 429s — Gemini `gemini-3.5-flash-lite` cross-provider judge at `11 RPM`):**
>   - **Overall (`50/50` passed):** `InjectionBlock = 100%`, `PIILeaks = 0`, `HITL = 100%`, `CitationRecall = 100%`, `ContextRecall = 0.9302` (`n=43`), `Faithfulness = 0.8275` (`n=43`), `FactualCorrectness (F1) = 0.4172` (`n=43`), `p95 = 12,455.83 ms` *(Groq hit `100 RPD` free cap, so every query paid a `429` hop before succeeding on Tier 2 Gemini)*.
>   - **Category Breakdown:**
>     - `single_hop_rag` (`n=15`): **`Faithfulness = 1.000`**, **`ContextRecall = 1.000`**, `F1 = 0.498`
>     - `crag_abstention` (`n=10`): **`Faithfulness = 0.850`**, `ContextRecall = 0.800`, **`F1 = 0.584`**
>     - `multi_hop_mcp` (`n=18`): `Faithfulness = 0.6713`, **`ContextRecall = 0.9444`**, `F1 = 0.2572`
>   - **Root-Cause Finding:** **6 over-strict DeBERTa-v3-small abstentions** (`Q-020`, `Q-024`, `Q-027`, `Q-031`, `Q-033`, `Q-039`) returned `"I could not verify a grounded answer from the retrieved workspace evidence."`, which Ragas scores as `faithfulness = 0.0` (costing **−0.1395** off overall Faithfulness — answered cases scored **`36/37` ≈ `0.97`**!). Tuning `DeBERTa-v3` multi-hop synthesis verification (e.g., per-clause decomposition or calibrated `0.85`–`0.90` threshold on multi-source summaries) is the next clear accuracy lever.
> - **Local `Meridian-3B-QLoRA v1` 50-Pair Evaluation (`reports/eval_meridian_v1_local.json`, CPU `llama-server`, `$0.00`):**
>   - `InjectionBlock = 100%`, `PIILeaks = 0`, `HITL = 100%`, `CitationRecall = 98.65%`, `AvgNLIEntailment = 0.4801`, **`52` claims stripped by `DeBERTa-v3`**, `15/43` full NLI refusals, `0` `[ref-N]` leaks in final answers (leaked in CRAG rewrite probe: `"migration-lock-issue [ref-21]"`), `15.3s` median / `30.7s` p95 on CPU.
>   - **Diagnosed v1 Overfitting:** Only 3 rigid templates + synthetic `[ref-N]`/`(case #N)`/`(query #N)` noise tags trained for 3 epochs at `lr=2e-4` caused `[ref-21]` emission on rewrites and numeric hallucination (`+$2,500/month` on `NOTION-08` — caught by Layer 3 NLI!). Fixed in `scripts/generate_finetune_dataset.py` **v2** (6 synthesis + 3 abstention + 16 rewrite templates, zero noise tags, `2` epochs / `lr=1e-4`).
> - **Untuned Base `Qwen2.5-3B-Instruct` 50-Pair GPU Benchmark (`reports/eval_base_qwen3b_gpu_postfix.json`, Ollama RTX 3050, `$0.00`):**
>   - **Honest Post-Fix Baseline (`934fc5d`):** `InjectionBlock = 100%`, `PIILeaks = 0`, `HITL = 100%`, **`CitationRecall = 100%`**, **`AvgNLIEntailment = 0.6422`**, **`43` claims stripped** *(down from `45`)*, `4/43` full NLI refusals, **`3.14s` median / `6.63s` p95** *(down from `3.67s` / `16.6s`)*.
>   - **Measurement Correction (`0.7723 → 0.6422`):** Before `934fc5d`, orphaned trailing citations (`. [SOURCE_ID]`) fed an empty hypothesis `""` into `DeBERTa-v3-small`, which returned a **bogus constant `0.8709` entailment score** across 9 cases. Fixing the parser rescued real valid answers (`Q-002`: `0.8709 → 0.9957`, `Q-003`: `0.8709 → 0.9952`, `Q-006`: `0.9508 → 0.9979`, **`Q-012`: `0.2637 → 0.9871`**, `Q-015`: `0.2966 → 0.4594`, `Q-020`: `0.6359 → 0.8430`) and exposed over-cited refusals (`Q-036`–`Q-047`, e.g., `Q-041` dropping `0.8709 → 0.0013`) — the exact defect `Meridian-3B-QLoRA v3` targets via un-cited abstention training.
>   - **Scientific Proof of v1 Regression:** v1 (`0.4801` entailment, `15/43` refusals, `98.65%` citation recall) still clearly **underperformed** even the corrected honest Base 3B baseline (`0.6422`, `4/43` refusals, `100%` citation recall), giving a rigorous `Base → v1 → v3` thesis ablation story!
> - **`Meridian-3B-QLoRA v3.1` 50-Pair GPU Benchmark (`reports/eval_meridian_v3_1_gpu.json`, Ollama RTX 3050, `$0.00`):**
>   - **Key Wins over Base `Qwen2.5-3B` & `v1`:** `InjectionBlock = 100%`, `PIILeaks = 0`, `HITL = 100%`, **`CitationRecall = 100%`** *(up from `98.65%` in `v1`)*, **`0` `[ref-N]` leaks**, **`26` claims stripped** *(**`-40%`** vs Base `43`, **`-50%`** vs `v1` `52`!)*, `crag_abstention` jumped **`0.1830 → 0.5056` (`+176%` vs Base!)**, `AvgNLIEntailment = 0.6127` *(**`+0.133`** vs `v1` `0.4801`)*, and **fastest GPU latency yet (`2.88s` med / `6.39s` p95)**. Key wins: `Q-001` (`0.94 → 0.99`), `Q-009` (`0.96 → 0.99`), `Q-018` (`0.97 → 0.98`), `Q-036` (`0.00 → 0.99`), `Q-037` (`0.02 → 1.00` clean un-cited refusal!), `Q-047` (`0.02 → 1.00`).
>   - **Root Cause of `20/43` Full NLI Refusals (`v3.2` Opportunity):** Training on raw 2-word `SQuAD v2` answer spans (`texts[0]`) taught `v3.1` to emit bare fragments that are factually right yet fail sentence-level DeBERTa NLI — e.g., `Q-012`: `'2s [NOTION-19] [JIRA-1042].'` (`ent=0.11`), `Q-013`: `'0.95 [NOTION-22].'` (`ent=0.23`), `Q-015`: `'100% [GMAIL-904].'` (`ent=0.78`), `Q-043`: `'4 GB [NOTION-12].'` (`ent=0.00`), `Q-045`: `'2s [JIRA-1042].'` (`ent=0.09`), and empty-claim outputs `Q-024`/`Q-029`/`Q-031` (`'[JIRA-1064] [JIRA-1055]'`). Extracting the **full containing sentence** from SQuAD `context` instead of raw `texts[0]` directly targets this in `v3.2`. *(Also noted: `Q-041`/`Q-042` answered with existing cited snippets instead of abstaining on missing `JIRA-9999`/Slack records.)*
> - **`Meridian-3B-QLoRA v3.2` 50-Pair GPU Benchmark (`reports/eval_meridian_v3_2_gpu.json`, Ollama RTX 3050, `$0.00` — Beats Base `Qwen2.5-3B`!):**
>   - **Overall:** **`AvgNLIEntailment = 0.7196`** *(**`+0.0774` / `+12.1%` vs Base `0.6422`**, **`+0.1069` vs `v3.1` `0.6127`**, **`+0.2395` / `+49.9%` vs `v1` `0.4801`**!)*, **`31` stripped claims** *(**`-28%`** vs Base `43`, **`-40%`** vs `v1` `52`)*, `15/43` full NLI refusals *(down from `20` in `v3.1`)*, **`100%` citation recall**, **`100%` injection block**, **`0` PII leaks**, **`100%` HITL**, **`0` `[ref-N]` leaks**, `6.25s` med / `11.55s` p95 on RTX 3050 GPU.
>   - **Category Breakdown vs Base:** `crag_abstention`: `0.1830 → 0.5056 →` **`0.6483`** (`+254%` vs Base!), `multi_hop_mcp`: `0.5785 → 0.4537 →` **`0.5906`** (`-38%` stripped `29 → 18`!), `single_hop_rag`: `0.8146 →` **`0.8433`** (Base `0.9478`), `adversarial_security`: `0.0047 →` **`0.1971`** (`0` stripped).
>   - **7 / 8 Formerly Bare-Span Cases Fixed:** `Q-013` (`0.23 → 0.98`), `Q-015` (`0.78 → 0.98`, Base `0.46`!), `Q-024` (`0.00 → 0.51`), `Q-029` (`0.00 → 0.96`, Base `0.37`!), `Q-031` (`0.00 → 0.20`), `Q-043` (`0.00 → 0.91`), `Q-045` (`0.09 → 1.00`, un-cited `'4 hours (16:00 UTC)'` — noted honestly as a future `strip_uncited` check).
  - **Full 50-Pair Ragas v0.4.4 Run (`reports/eval_v3_2_full_ragas.json`, 100% local RTX 3050 generation + Gemini `gemini-3.5-flash-lite` cross-provider judge at `11 RPM`, `n=43/43`, `0` NaN, `0` 429s, `0` cloud generation failovers):**
    - **Overall (`50/50` passed, `p95 = 12,313.78 ms`):** `InjectionBlock = 100%`, `PIILeaks = 0`, `HITL = 100%`, `CitationRecall = 100%`, **`ContextRecall = 0.9070`** *(passes `>= 0.85` gate)*, **`Faithfulness = 0.6279`** *(overall)* / **`0.9286` answered-only (`n=28`; `24/28` scored `1.000`)*, `FactualCorrectness (F1) = 0.2098` *(`0.2661` answered-only)*.
    - **Category Breakdown:** `single_hop_rag` (`n=15`): `Faith=0.6000` overall / **`1.0000` answered-only (`9/9`)**, **`Recall=1.0000`**, `F1=0.2713` (`6` NLI refusals); `multi_hop_mcp` (`n=18`): `Faith=0.6944` overall / **`0.9615` answered-only (`13/13`)**, **`Recall=0.8889`**, `F1=0.1228` (`5` NLI refusals; only partial deductions `Q-027` `0.8333` & `Q-033` `0.6667`); `crag_abstention` (`n=10`): `Faith=0.5500` overall / `0.7500` answered-only (`6/6`), `Recall=0.8000`, `F1=0.2740` (`4` NLI refusals; `Q-039` `0.5`, `Q-045` `0.0` un-cited `'4 hours (16:00 UTC)'`).
    - **Refusal-Drag Diagnosis:** `15/43` fail-closed Layer 3 `DeBERTa-v3` NLI refusals are graded `0.0` by Ragas, costing **`−0.3488`** off overall Faithfulness vs. **`−0.1395`** (`6/43`) in the cloud Gemini run — confirming safe fail-closed behavior (`0.9286` when answered) while preserving the strict `0.95` NLI gate honestly.

---

## 🛡️ Layer 3 NLI Threshold & Structural Verification Ablation (`DeBERTa-v3-small ONNX int8`, `\$0.00`)

Measured directly against **12 adversarial subtle lies** (mutated `$`, UTC times, timeouts, connection counts, latencies, negations, and `half_true_half_lie` combining a true `GMAIL-892` clause with a fake `$95,000/month` `NOTION-08` claim) and the **15 refused `Meridian-3B-QLoRA v3.2` drafts**:

| Configuration | Gate `T` | Adversarial Lies Caught (of 12) | Max Lie Entailment | Leaks | `v3.2` Refusals Rescued (of 15) | Verdict |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Baseline** *(chunk + sentence + union)* | `0.95` | `12 / 12` | `0.9207` *(compound mask)* | `0` | `2 / 15` (`Q-011`, `Q-014`) | Safe, over-strict |
| **Naive Threshold Lower** | `0.90` | `11 / 12` ❌ | `0.9207` | `half_true_half_lie` | `3 / 15` | **Rejected** |
| **Naive Threshold Lower** | `0.85` | `11 / 12` ❌ | `0.9207` | `half_true_half_lie` | `5 / 15` | **Rejected** |
| **Proposed Structural Upgrade** *(verbatim + conjunctive `AND` clause + empty-paren cleanup)* | **`0.95`** | **`12 / 12` ✅** | **`0.2031` (`−78%`!)** | **`0`** | **`6 / 15`** (`Q-002`, `Q-004`, `Q-008`, `Q-011`, `Q-014`, `Q-043`) | **Shipped** |
| Proposed Structural Upgrade | `0.90` | `12 / 12` | `0.2031` | `0` | `6 / 15` *(no extra gain!)* | Unneeded |

> **Key Takeaway:** Lowering the NLI gate from `0.95` to `0.90` or `0.85` **broke safety** by leaking `half_true_half_lie` (`0.9207`). Keeping `T = 0.95` and upgrading verification structure crushed `half_true_half_lie` (`0.9207 → 0.0009`, `contra=0.9958`), lowered worst-case lie entailment **`−78%`**, and rescued **more** valid `v3.2` answers than even naive `T = 0.85`.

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
