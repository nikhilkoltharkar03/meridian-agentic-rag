"""Tests verifying the Meridian-3B-QLoRA synthetic dataset generator and Modelfile."""

import json
import re
from collections import Counter
from pathlib import Path

from scripts.generate_finetune_dataset import generate_splits, write_jsonl

_CITATION_RE = re.compile(r"\[[A-Z]+-\d+\]")


def test_generate_splits_counts_schema_and_citations(tmp_path: Path) -> None:
    """Generator outputs exact 900/300/300 train + 90/30/30 val splits with valid citations."""
    train, val = generate_splits(seed=42)
    assert len(train) == 1500
    assert len(val) == 150

    train_counts = Counter(item["task"] for item in train)
    assert train_counts["grounded_synthesis"] == 900
    assert train_counts["safe_abstention"] == 300
    assert train_counts["crag_reformulation"] == 300

    val_counts = Counter(item["task"] for item in val)
    assert val_counts["grounded_synthesis"] == 90
    assert val_counts["safe_abstention"] == 30
    assert val_counts["crag_reformulation"] == 30

    for row in (*train[:30], *val[:30]):
        roles = [msg["role"] for msg in row["messages"]]
        assert roles == ["system", "user", "assistant"]
        if row["task"] == "grounded_synthesis":
            citations = _CITATION_RE.findall(row["messages"][2]["content"])
            assert len(citations) >= 3

    out_file = tmp_path / "train.jsonl"
    write_jsonl(train[:5], out_file)
    loaded = [json.loads(line) for line in out_file.read_text(encoding="utf-8").splitlines()]
    assert len(loaded) == 5


def test_generate_splits_are_disjoint_from_eval_dataset() -> None:
    """Synthetic fine-tuning prompts must not leak fixture IDs used in `eval_dataset.json`."""
    train, val = generate_splits(seed=42)
    forbidden = ("JIRA-1042", "JIRA-1048", "GMAIL-892", "GMAIL-999", "NOTION-08")
    for row in (*train, *val):
        blob = " ".join(msg["content"] for msg in row["messages"])
        for token in forbidden:
            assert token not in blob, f"Eval fixture leakage detected: {token}"


def test_modelfile_and_colab_notebook_exist_and_parse() -> None:
    """Verify Ollama `Modelfile` and Colab notebook JSON structure are intact."""
    modelfile = Path("Modelfile").read_text(encoding="utf-8")
    assert "meridian-3b-qlora-Q4_K_M.gguf" in modelfile
    assert "num_ctx 4096" in modelfile

    nb = json.loads(Path("notebooks/train_meridian_3b_qlora.ipynb").read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4
    assert len(nb["cells"]) >= 8
