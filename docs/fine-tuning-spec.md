# 🧪 Custom Local Model Fine-Tuning Specification (`Meridian-3B-QLoRA`)

**Project:** Enterprise Agentic RAG System with Evaluation & Guardrails  
**Custom Model Name:** `meridian-3b-qlora`  
**Base Model:** `Qwen/Qwen2.5-3B-Instruct` (Apache 2.0)  
**Training Platform:** Free Google Colab T4 (16 GB VRAM) or Kaggle T4x2 (~45 min)  
**Serving Runtime:** Quantized `GGUF (Q4_K_M, ~1.9 GB)` via local **Ollama** (`http://localhost:11434/v1`)  

---

## 🎯 1. Why Fine-Tune a 3B Model Instead of Pre-Training from Scratch?

1. **Zero API Rate Limits Forever:** Serves as **Tier 4 (Unlimited Local & Privacy Mode)** alongside our Quota-Optimized Cloud cascade (`Groq` $\rightarrow$ `Gemini` $\rightarrow$ `OpenRouter`). Even with zero internet or exhausted cloud keys, the entire RAG system works locally at \$0 cost.
2. **Domain Specialization:** Out-of-the-box 3B models frequently hallucinate unsupported details or forget strict inline citation tags (`[JIRA-1042]`). Fine-tuning with QLoRA teaches the 3B model strict grounded synthesis, refusal when context is missing, and clean JSON schema adherence.
3. **Research-Grade Placement & Thesis Benchmark:** Enables a real scientific ablation study on our **50-Pair Ragas Golden Dataset**:
   * **Untuned Base `Qwen2.5-3B-Instruct`** vs. **Custom Fine-Tuned `Meridian-3B-QLoRA`** vs. **Cloud `Groq Llama-3.3-70B`**.

---

## 📚 2. Synthetic & Curated Training Dataset (`data/finetune/`)

| Subset | Count | Input Format | Target Output Behavior |
| :--- | :--- | :--- | :--- |
| **1. Grounded Multi-Hop Synthesis** | 900 | Sanitized query + Top-5 retrieved Jira/Gmail/Notion chunks | Concise structured JSON answer with verbatim `[SOURCE_ID]` citations on every claim |
| **2. Safe Abstention (No Hallucination)** | 300 | Query + irrelevant or partial chunks (context missing key fact) | Explicit refusal (*"The retrieved workspace documents do not contain..."*) without fabricating facts |
| **3. CRAG Query Reformulation** | 300 | Ambiguous/low-relevance query + weak initial snippet | Sharpened search keywords + optional JQL/filter query |
| **4. Validation Split** | 150 | Held-out stratified mix across all 3 tasks (never overlapping `eval_dataset.json`) | Used for early stopping and loss tracking |

---

## ⚙️ 3. Free-Tier QLoRA Training Recipe (Unsloth + TRL)

Run in a single reproducible Colab/Kaggle notebook (`notebooks/train_meridian_3b_qlora.ipynb`):

* **Framework:** `unsloth` + `trl` (`SFTTrainer`) + `bitsandbytes` (4-bit NF4)
* **LoRA Hyperparameters:**
  * Rank (`r`): `16`
  * Alpha (`lora_alpha`): `32`
  * Target Modules: `["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]`
  * Learning Rate: `2e-4` (cosine scheduler, 3 epochs, batch size `2` with gradient accumulation `8`)
  * Max Sequence Length: `4096` tokens (easily covers Top-5 retrieved chunks + system prompt)
* **Compute Cost:** **\$0** (~35–50 minutes on a free Google Colab T4 GPU).

---

## 📦 4. GGUF Quantization, Ollama Packaging & Hugging Face Release

1. **Export to GGUF (`Q4_K_M`):**
   ```python
   model.save_pretrained_gguf("meridian-3b-qlora", tokenizer, quantization_method="q4_k_m")
   ```
   *(Output size: ~1.9 GB; runs cleanly inside ~2.3 GB RAM on CPU or 4 GB+ laptop GPUs.)*
2. **Publish to Hugging Face Hub:**
   * Upload the LoRA adapter, `GGUF` file, training loss curves, and benchmark card to `huggingface.co/<your-username>/meridian-3b-qlora`.
3. **Register Locally in Ollama (`Modelfile`):**
   ```dockerfile
   FROM ./meridian-3b-qlora-Q4_K_M.gguf
   PARAMETER temperature 0.0
   PARAMETER num_ctx 4096
   SYSTEM "You are a strictly grounded enterprise assistant. Cite every claim with [SOURCE_ID]. If context is insufficient, state so explicitly."
   ```
   ```powershell
   ollama create meridian-3b-qlora -f Modelfile
   ```
4. **Consume via OpenAI-Compatible Endpoint:**
   * Backend connects to `OLLAMA_BASE_URL="http://localhost:11434/v1"` with `model="meridian-3b-qlora"` via `ChatOpenAI(base_url=..., api_key="ollama")`, plugging straight into LangChain's `with_fallbacks(...)` cascade.

---

## 📊 5. Thesis & Placement Ablation Table (50-Pair Golden Dataset)

Fill this table after running `python -m tests.eval_runner --compare-models`:

| Model Variant | Runtime | API Cost / 1k Queries | Faithfulness (Ragas) | Correctness | Citation NLI ($\ge 95\%$) | p95 Latency |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Base `Qwen2.5-3B-Instruct`** | Local Ollama | \$0.00 | *(Baseline)* | *(Baseline)* | *(Baseline)* | *(Local)* |
| **Custom `Meridian-3B-QLoRA`** | Local Ollama | **\$0.00** | *(Target $\ge 88\%$)* | *(Target $\ge 83\%$)* | *(Target $\ge 95\%$)* | *(~2–5s)* |
| **Groq `Llama-3.3-70B`** | Cloud Primary | \$0.00 *(Free Tier)* | *(Target $\ge 90\%$)* | *(Target $\ge 85\%$)* | *(Target $\ge 95\%$)* | *(< 2.5s)* |
