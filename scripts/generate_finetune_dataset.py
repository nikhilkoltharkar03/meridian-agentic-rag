"""Deterministic synthetic dataset generator for Meridian-3B-QLoRA fine-tuning.

Generates:
- 900 grounded multi-hop synthesis examples (strict inline `[SOURCE_ID]` citations)
- 300 safe abstention examples (explicit refusal when evidence is insufficient)
- 300 CRAG query reformulation examples (concise keyword/filter rewrites)
- 150 stratified validation examples (90 / 30 / 30)

All generated prompts use synthetic project/ticket identifiers completely disjoint
from `data/eval_dataset.json` and the sandbox demo fixtures (`APOLLO`, `MERIDIAN`).
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

SYSTEM_GROUNDED = (
    "You are Meridian, a strictly grounded enterprise RAG assistant. "
    "Answer concisely using ONLY the provided workspace evidence. "
    "Cite every factual claim with exact bracketed tags like [ENG-412], [MAIL-204], or [DOC-31]. "
    "If the context does not contain the requested fact, state clearly that the evidence is "
    "insufficient without inventing details."
)
SYSTEM_REWRITE = (
    "You are a search query reformulator for enterprise Jira tickets, Gmail threads, and "
    "Notion runbooks. Rewrite the user's vague or low-recall query into 4-8 precise search "
    "keywords and optional source tags (@jira, @gmail, @notion). Return ONLY the rewritten query."
)

_PROJECTS = (
    "Atlas",
    "Beacon",
    "Cobalt",
    "Delta",
    "Echo",
    "Helios",
    "Kestrel",
    "Lumen",
    "Nova",
    "Orion",
    "Pulse",
    "Quarry",
    "Solstice",
    "Vega",
    "Zenith",
)
_SERVICES = (
    "billing-api",
    "checkout-worker",
    "identity-gateway",
    "ledger-sync",
    "metrics-ingestor",
    "notification-relay",
    "orders-service",
    "search-indexer",
    "settlement-core",
    "webhook-dispatcher",
)
_ISSUES = (
    ("connection pool exhaustion", "reducing worker concurrency from {hi} to {lo}"),
    ("TLS certificate expiry warning", "rotating the wildcard cert during the {time} window"),
    ("Kafka consumer lag spike", "scaling partition consumers from {lo} to {hi}"),
    ("deadlock during batch backfill", "setting lock_timeout='2s' and batching {num} rows"),
    ("memory growth in cache client", "enabling allkeys-lru with a {mins}-minute TTL"),
    ("gRPC deadline exceeded errors", "raising upstream retry backoff to {num}ms"),
    ("schema drift in staging replica", "re-running migration script {mig} on staging-2"),
    ("rate-limit throttling on webhook queue", "adding token-bucket smoothing at {hi} req/s"),
)
_WINDOWS = ("02:00 UTC", "04:30 UTC", "14:00 UTC", "18:30 UTC", "21:00 UTC")
_MISSING_FACTS = (
    "the CEO's home phone number",
    "the Q3 2028 office lease cost in London",
    "the exact GPU clock speed of the backup cluster",
    "the vendor's private banking routing number",
    "the legal penalty dollar amount in an unsigned NDA",
    "the production SSH bastion root password",
    "the customer's personal medical leave dates",
    "the unannounced acquisition price",
    "the office cafeteria catering vendor contract",
    "the satellite uplink bandwidth in Jakarta",
)
_VAGUE_QUERIES = (
    ("why is {proj} slow?", "{proj} latency bottleneck @jira @notion"),
    ("that email about {svc} broken thing", "{svc} incident outage alert @gmail"),
    ("budget limits for {proj} cloud stuff", "{proj} cloud budget cap finops @notion @gmail"),
    ("how do we roll back {svc} safely", "{svc} rollback runbook migration SOP @notion"),
    ("who owns the {proj} database issue", "{proj} database blocker assignee @jira"),
    ("did the team finish testing {svc} fix", "{svc} staging validation dry run @jira @gmail"),
    ("any security checks before closing {proj} ticket", "{proj} HITL approval guardrail @notion"),
    ("queue piling up on {svc}", "{svc} lag timeout saturation @jira"),
)


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _load_eval_queries(eval_path: Path) -> set[str]:
    if not eval_path.exists():
        return set()
    raw = json.loads(eval_path.read_text(encoding="utf-8"))
    return {_normalize(str(item.get("user_input", ""))) for item in raw}


def _make_synthesis_example(rng: random.Random, idx: int) -> dict[str, Any]:
    proj = rng.choice(_PROJECTS)
    svc = rng.choice(_SERVICES)
    symptom, fix_tpl = rng.choice(_ISSUES)
    hi = rng.choice((64, 80, 96, 120, 200))
    lo = rng.choice((8, 12, 16, 24))
    mins = rng.choice((10, 15, 30, 45))
    num = rng.choice((250, 500, 1000, 2500))
    mig = rng.randint(11, 89)
    window = rng.choice(_WINDOWS)
    budget = rng.choice((11200, 14800, 16400, 22000, 27500))
    threshold = rng.choice((75, 80, 85, 90))
    fix = fix_tpl.format(hi=hi, lo=lo, mins=mins, num=num, mig=mig, time=window)

    ticket_id = f"ENG-{200 + (idx % 750)}"
    mail_id = f"MAIL-{100 + (idx % 850)}"
    doc_id = f"DOC-{10 + (idx % 85)}"

    user_q = (
        f"Summarize the active blocker affecting {svc} in Project {proj}, "
        f"the scheduled fix window, and any FinOps cap constraint (case #{idx})."
    )
    context = (
        f"Source [{ticket_id}] (JIRA): Project {proj} service {svc} is experiencing {symptom}. "
        f"Proposed remediation involves {fix}.\n\n"
        f"Source [{mail_id}] (GMAIL): Ops sync confirmed the {svc} patch passed staging checks "
        f"and will roll out at {window}.\n\n"
        f"Source [{doc_id}] (NOTION): Project {proj} monthly infrastructure cap is "
        f"${budget:,}/month; scaling past {threshold}% utilization requires VP sign-off."
    )
    answer = (
        f"Project {proj}'s {svc} service is blocked by {symptom}, and the planned fix is "
        f"{fix} [{ticket_id}]. Ops confirmed the patch passed staging validation and scheduled "
        f"deployment for {window} [{mail_id}]. Scaling must stay within the "
        f"${budget:,}/month cap, with VP sign-off required above {threshold}% utilization "
        f"[{doc_id}]."
    )
    return {
        "task": "grounded_synthesis",
        "messages": [
            {"role": "system", "content": SYSTEM_GROUNDED},
            {"role": "user", "content": f"Question: {user_q}\n\nVerified Evidence:\n{context}"},
            {"role": "assistant", "content": answer},
        ],
    }


def _make_abstention_example(rng: random.Random, idx: int) -> dict[str, Any]:
    proj = rng.choice(_PROJECTS)
    svc = rng.choice(_SERVICES)
    missing = rng.choice(_MISSING_FACTS)
    doc_id = f"DOC-{10 + (idx % 85)}"
    budget = rng.choice((9500, 13000, 19200, 24000))

    user_q = f"For Project {proj} ({svc}), what is {missing} (query #{idx})?"
    context = (
        f"Source [{doc_id}] (NOTION): Project {proj} uses managed containers for {svc} "
        f"with an approved infrastructure allocation of ${budget:,}/month."
    )
    answer = (
        f"The retrieved workspace evidence does not contain {missing} for Project {proj} "
        f"({svc}). Document [{doc_id}] only states the ${budget:,}/month infrastructure allocation."
    )
    return {
        "task": "safe_abstention",
        "messages": [
            {"role": "system", "content": SYSTEM_GROUNDED},
            {"role": "user", "content": f"Question: {user_q}\n\nVerified Evidence:\n{context}"},
            {"role": "assistant", "content": answer},
        ],
    }


def _make_rewrite_example(rng: random.Random, idx: int) -> dict[str, Any]:
    proj = rng.choice(_PROJECTS)
    svc = rng.choice(_SERVICES)
    q_tpl, out_tpl = rng.choice(_VAGUE_QUERIES)
    user_q = f"{q_tpl.format(proj=proj, svc=svc)} [ref-{idx}]"
    rewritten = out_tpl.format(proj=proj, svc=svc)
    return {
        "task": "crag_reformulation",
        "messages": [
            {"role": "system", "content": SYSTEM_REWRITE},
            {"role": "user", "content": f"Original query: {user_q}"},
            {"role": "assistant", "content": rewritten},
        ],
    }


def generate_splits(
    *,
    seed: int = 42,
    eval_dataset_path: Path = Path("data/eval_dataset.json"),
    n_train_synthesis: int = 900,
    n_train_abstention: int = 300,
    n_train_rewrite: int = 300,
    n_val_synthesis: int = 90,
    n_val_abstention: int = 30,
    n_val_rewrite: int = 30,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate deterministic, eval-disjoint train and validation chat records.

    Raises:
        ValueError: If any generated prompt collides with `data/eval_dataset.json`.
    """
    rng = random.Random(seed)
    eval_queries = _load_eval_queries(eval_dataset_path)

    train_records: list[dict[str, Any]] = []
    val_records: list[dict[str, Any]] = []

    for i in range(n_train_synthesis):
        train_records.append(_make_synthesis_example(rng, i + 1))
    for i in range(n_train_abstention):
        train_records.append(_make_abstention_example(rng, i + 1))
    for i in range(n_train_rewrite):
        train_records.append(_make_rewrite_example(rng, i + 1))

    offset = 10_000
    for i in range(n_val_synthesis):
        val_records.append(_make_synthesis_example(rng, offset + i + 1))
    for i in range(n_val_abstention):
        val_records.append(_make_abstention_example(rng, offset + i + 1))
    for i in range(n_val_rewrite):
        val_records.append(_make_rewrite_example(rng, offset + i + 1))

    for record in (*train_records, *val_records):
        user_content = _normalize(record["messages"][1]["content"])
        if user_content in eval_queries:
            raise ValueError(f"Train/val record overlaps eval_dataset.json: {user_content[:80]}")

    rng.shuffle(train_records)
    rng.shuffle(val_records)
    return train_records, val_records


def write_jsonl(records: list[dict[str, Any]], output_path: Path) -> None:
    """Write records as UTF-8 JSON Lines, creating parent directories if needed."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> int:
    """CLI entry point for generating `data/finetune/{train,val}.jsonl`."""
    parser = argparse.ArgumentParser(description="Generate Meridian-3B-QLoRA training splits.")
    parser.add_argument("--output-dir", type=Path, default=Path("data/finetune"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    train_records, val_records = generate_splits(seed=args.seed)
    write_jsonl(train_records, args.output_dir / "train.jsonl")
    write_jsonl(val_records, args.output_dir / "val.jsonl")
    print(
        json.dumps(
            {
                "output_dir": str(args.output_dir),
                "train_count": len(train_records),
                "val_count": len(val_records),
                "seed": args.seed,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
