"""Deterministic synthetic dataset generator (v2) for Meridian-3B-QLoRA fine-tuning.

Improvements over v1 (after real GGUF evaluation caught `[ref-N]` leakage &
numeric hallucinations):
- Removes ALL synthetic uniqueness noise tags (`[ref-N]`, `(case #N)`, `(query #N)`).
- Aligns system prompts & ID prefixes (`[JIRA-…]`, `[GMAIL-…]`, `[NOTION-…]`, `[DOC-…]`)
  with Meridian's production runtime prompt (`src/agents/graph.py`).
- Uses 6 distinct grounded synthesis patterns (prose, multi-bullet status summary,
  strict single-fact extraction, root-cause/fix/cap comparison, timeline+owner,
  and email+SOP reconciliation) so the model generalizes without memorizing 1 template.
- Strictly forbids inventing extra numbers in answers; every digit traces to a source.
- Keeps 100% disjoint synthetic IDs (never leaking `eval_dataset.json` or demo fixtures).

Generates:
- 900 grounded synthesis examples (3+ inline `[SOURCE_ID]` citations where multi-hop)
- 300 safe abstention examples (varied missing-fact phrasings & refusals)
- 300 CRAG query reformulation examples (clean 4-8 keywords, zero `[ref-N]` artifacts)
- 150 stratified validation examples (90 / 30 / 30)
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path
from typing import Any

SYSTEM_GROUNDED = (
    "You are Meridian, an enterprise grounded RAG assistant. "
    "Answer concisely using ONLY the provided verified workspace evidence. "
    "Attach exact bracketed source citations like [JIRA-412], [GMAIL-204], [NOTION-31], or "
    "[DOC-101] at the end of every factual sentence. When citing multiple sources on one "
    "sentence, write separate brackets like [JIRA-412] [GMAIL-204]. Never quote raw email "
    "headers (From:, Date:, To:, Subject:) or invent facts, dollar amounts, or owners not "
    "explicitly present in the evidence. If the evidence is insufficient, say so explicitly."
)
SYSTEM_REWRITE = (
    "Rewrite the user's enterprise search query into 4-8 concise keywords optimized for "
    "Jira tickets, Gmail threads, and Notion docs. Include optional source tags (@jira, "
    "@gmail, @notion) when helpful. Return ONLY the rewritten query."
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
_TEAMS = (
    "Platform-SRE",
    "Core-DBA",
    "Payments-Eng",
    "Identity-Ops",
    "FinOps-Review",
    "Release-Eng",
)
_PEOPLE = (
    "Rohan",
    "Meera",
    "Kabir",
    "Ananya",
    "Vikram",
    "Devika",
    "Siddharth",
    "Neha",
)
_STATUSES = ("In Progress", "Blocked", "In Review", "Open", "Done")
_PRIORITIES = ("P0", "P1", "P2")
_ENVS = ("staging-1", "staging-2", "preprod-eu", "canary-us", "sandbox-ap")
_ISSUES = (
    ("connection pool exhaustion", "reducing worker concurrency from {hi} to {lo}"),
    ("TLS certificate expiry warning", "rotating the wildcard cert during the {time} window"),
    ("Kafka consumer lag spike", "scaling partition consumers from {lo} to {hi}"),
    ("deadlock during batch backfill", "setting lock_timeout='2s' and batching {num} rows"),
    ("memory growth in cache client", "enabling allkeys-lru with a {mins}-minute TTL"),
    ("gRPC deadline exceeded errors", "raising upstream retry backoff to {num}ms"),
    ("schema drift in staging replica", "re-running migration script {mig} on {env}"),
    ("rate-limit throttling on webhook queue", "adding token-bucket smoothing at {hi} req/s"),
    ("idle-in-transaction session spike", "configuring statement_timeout to {mins}s"),
    ("DNS lookup jitter on egress proxy", "increasing local resolver cache TTL to {num}s"),
)
_WINDOWS = ("02:00 UTC", "04:30 UTC", "10:15 UTC", "14:00 UTC", "18:30 UTC", "21:00 UTC")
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
    "the approved 99.999% SLA penalty rate",
    "the personal home address of the VP of Engineering",
    "last night's Slack war-room transcript",
    "the Q1 2029 hiring headcount budget",
)
_VAGUE_QUERIES = (
    ("why is {proj} slow?", "{proj} latency bottleneck performance @jira @notion"),
    ("that email about {svc} broken thing", "{svc} incident outage alert @gmail"),
    ("budget limits for {proj} cloud stuff", "{proj} cloud budget cap finops @notion @gmail"),
    ("how do we roll back {svc} safely", "{svc} rollback runbook migration SOP @notion"),
    ("who owns the {proj} database issue", "{proj} database blocker assignee @jira"),
    ("did the team finish testing {svc} fix", "{svc} staging validation dry run @jira @gmail"),
    ("any security checks before closing {proj} ticket", "{proj} HITL approval guardrail @notion"),
    ("queue piling up on {svc}", "{svc} lag timeout saturation @jira"),
    ("latest status on {svc} deploy", "{svc} deployment release status @jira @gmail"),
    ("where is the {proj} escalation policy", "{proj} escalation SOP P0 @notion"),
    ("what caused the {svc} restart loop", "{svc} OOM crash restart root cause @jira"),
    ("finance approval thread for {proj}", "{proj} finance approval threshold @gmail @notion"),
    ("compare {svc} load test numbers", "{svc} write load benchmark req/s @notion @jira"),
    ("are there open blockers in {proj}", "{proj} open blocked P0 P1 @jira"),
    ("email about migration lock timeout", "migration lock timeout database @gmail @jira"),
    ("doc covering failover tiers for {proj}", "{proj} failover tiers cache @notion"),
)
_REWRITE_PREFIXES = ("", "Please check ", "Can you find ", "Quick search: ", "Need info on ")


def _normalize(text: str) -> str:
    return " ".join(text.lower().split())


def _load_eval_queries(eval_path: Path) -> set[str]:
    if not eval_path.exists():
        return set()
    raw = json.loads(eval_path.read_text(encoding="utf-8"))
    return {_normalize(str(item.get("user_input", ""))) for item in raw}


def _safe_ids(rng: random.Random, idx: int) -> tuple[str, str, str, str]:
    """Generate realistic workspace IDs disjoint from `eval_dataset.json` (1042-1064, 892-904)."""
    jira_num = 200 + ((idx * 7 + rng.randint(0, 3)) % 700)  # 200..899 (never 1042..1064)
    gmail_num = 100 + ((idx * 5 + rng.randint(0, 3)) % 700)  # 100..799 (never 892..999)
    notion_num = 30 + ((idx * 3 + rng.randint(0, 2)) % 65)  # 30..94 (never 08..22)
    doc_num = 110 + ((idx * 11 + rng.randint(0, 4)) % 200)  # 110..309
    return f"JIRA-{jira_num}", f"GMAIL-{gmail_num}", f"NOTION-{notion_num}", f"DOC-{doc_num}"


def _make_synthesis_example(rng: random.Random, idx: int) -> dict[str, Any]:
    proj = rng.choice(_PROJECTS)
    svc = rng.choice(_SERVICES)
    symptom, fix_tpl = rng.choice(_ISSUES)
    env = rng.choice(_ENVS)
    hi = rng.choice((64, 80, 96, 120, 200, 400))
    lo = rng.choice((8, 12, 16, 24))
    mins = rng.choice((10, 15, 30, 45))
    num = rng.choice((250, 500, 1000, 2500))
    mig = rng.randint(11, 89)
    window = rng.choice(_WINDOWS)
    budget = rng.choice((11200, 14800, 16400, 22000, 27500, 31000))
    threshold = rng.choice((75, 80, 85, 90))
    owner = rng.choice(_TEAMS)
    person_a, person_b = rng.sample(_PEOPLE, 2)
    status_a, status_b, status_c = (rng.choice(_STATUSES) for _ in range(3))
    prio_a, prio_b = rng.choice(_PRIORITIES), rng.choice(_PRIORITIES)
    fix = fix_tpl.format(hi=hi, lo=lo, mins=mins, num=num, mig=mig, time=window, env=env)

    ticket_id, mail_id, doc_id, upload_id = _safe_ids(rng, idx)
    variant = idx % 6

    if variant == 0:
        user_q = (
            f"Summarize the active blocker affecting {svc} in Project {proj}, "
            f"the scheduled fix window, and any FinOps cap constraint."
        )
        context = (
            f"Source [{ticket_id}] (JIRA): Project {proj} service {svc} is experiencing {symptom}. "
            f"Proposed remediation involves {fix}.\n\n"
            f"Source [{mail_id}] (GMAIL): Ops sync confirmed the {svc} patch passed checks on "
            f"{env} and will roll out at {window}.\n\n"
            f"Source [{doc_id}] (NOTION): Project {proj} monthly infrastructure cap is "
            f"${budget:,}/month; scaling past {threshold}% utilization requires VP sign-off."
        )
        answer = (
            f"Project {proj}'s {svc} service is blocked by {symptom}, and the planned fix is "
            f"{fix} [{ticket_id}]. Ops confirmed the patch passed {env} checks and is scheduled "
            f"for rollout at {window} [{mail_id}]. Scaling must remain within the "
            f"${budget:,}/month cap, with VP sign-off required above {threshold}% utilization "
            f"[{doc_id}]."
        )
    elif variant == 1:
        t2_id = f"JIRA-{200 + ((idx * 13 + 11) % 700)}"
        t3_id = f"JIRA-{200 + ((idx * 17 + 23) % 700)}"
        user_q = f"Summarize the three active {proj} Jira issues, their statuses, and assignees."
        context = (
            f"Source [{ticket_id}] (JIRA): {svc} {symptom} | Status: {status_a} | "
            f"Priority: {prio_a} | Assignee: {owner}.\n\n"
            f"Source [{t2_id}] (JIRA): {svc} alert threshold tuning | Status: {status_b} | "
            f"Priority: {prio_b} | Assignee: {person_a}.\n\n"
            f"Source [{t3_id}] (JIRA): {proj} audit log rotation | Status: {status_c} | "
            f"Priority: {prio_b} | Assignee: {person_b}."
        )
        answer = (
            f"The three active {proj} Jira issues are:\n\n"
            f"- **{ticket_id}** ({svc} {symptom}) has status {status_a} and is assigned to "
            f"{owner} [{ticket_id}].\n"
            f"- **{t2_id}** ({svc} alert threshold tuning) has status {status_b} and is assigned "
            f"to {person_a} [{t2_id}].\n"
            f"- **{t3_id}** ({proj} audit log rotation) has status {status_c} and is assigned to "
            f"{person_b} [{t3_id}]."
        )
    elif variant == 2:
        # Strict numeric-fidelity single-fact extraction (prevents inventing extra $ amounts!)
        user_q = (
            f"What is the exact approved monthly cap for {proj}, who owns {svc}, "
            f"and when does the patch deploy?"
        )
        context = (
            f"Source [{doc_id}] (NOTION): Approved monthly cloud cap for Project {proj} is "
            f"${budget:,}/month, including a reserved failover buffer.\n\n"
            f"Source [{ticket_id}] (JIRA): Service {svc} is owned by {owner}.\n\n"
            f"Source [{mail_id}] (GMAIL): Deployment of the {svc} fix is scheduled for {window}."
        )
        answer = (
            f"The approved monthly cloud cap for Project {proj} is ${budget:,}/month, including "
            f"a reserved failover buffer [{doc_id}]. Service {svc} is owned by {owner} "
            f"[{ticket_id}]. Deployment of the fix is scheduled for {window} [{mail_id}]."
        )
    elif variant == 3:
        # Comparison across Notion doc, Jira ticket, and uploaded doc (zero extra figures)
        user_q = (
            f"Compare the {proj} traffic note in {doc_id} with the test load in {ticket_id} "
            f"and checklist guidance in {upload_id}."
        )
        context = (
            f"Source [{doc_id}] (NOTION): Traffic report notes {svc} reaches {hi} writes/sec "
            f"during peak login periods.\n\n"
            f"Source [{ticket_id}] (JIRA): Engineers reproduced {symptom} under a {hi} req/s "
            f"load on {env}.\n\n"
            f"Source [{upload_id}] (UPLOAD): Release checklist mandates {env} dry-run approval "
            f"before promoting {svc}."
        )
        answer = (
            f"{doc_id} reports that {svc} reaches {hi} writes/sec during peak login periods "
            f"[{doc_id}]. {ticket_id} notes that engineers reproduced {symptom} under a "
            f"{hi} req/s load on {env} [{ticket_id}]. The release checklist requires {env} "
            f"dry-run approval prior to promoting {svc} [{upload_id}]."
        )
    elif variant == 4:
        # Multi-source separate-bracket synthesis (matches Graph NLI verifier!)
        user_q = (
            f"What governance checks apply before scaling {proj}'s {svc} cluster "
            f"and who signed off?"
        )
        context = (
            f"Source [{doc_id}] (NOTION): Scaling {proj} past {threshold}% utilization requires "
            f"written approval from {owner} and HITL review.\n\n"
            f"Source [{mail_id}] (GMAIL): {person_a} confirmed finance review stays capped at "
            f"${budget:,}/month for {proj}.\n\n"
            f"Source [{ticket_id}] (JIRA): Rollback validation on {env} must complete before "
            f"closing {ticket_id}."
        )
        answer = (
            f"Scaling {proj} above {threshold}% utilization requires written approval from "
            f"{owner} and HITL review [{doc_id}]. {person_a} confirmed finance keeps the cap at "
            f"${budget:,}/month [{mail_id}]. Rollback validation on {env} must finish before "
            f"closing the ticket [{ticket_id}]."
        )
    else:
        # Email + Jira + Notion concise root-cause brief (no raw email headers!)
        user_q = f"What caused the {svc} incident in {proj}, and what is the mitigation plan?"
        context = (
            f"Source [{mail_id}] (GMAIL): From: ops@example.internal | Date: 2026-09-12T08:00:00Z "
            f"| Subject: {proj} {svc} alert. {person_b} flagged {symptom} on {env}.\n\n"
            f"Source [{ticket_id}] (JIRA): Root cause isolated to {svc}; mitigation is {fix}.\n\n"
            f"Source [{doc_id}] (NOTION): Post-incident SOP requires updating the {svc} runbook "
            f"within 24 hours after recovery."
        )
        answer = (
            f"{person_b} flagged {symptom} affecting {svc} on {env} [{mail_id}]. The planned "
            f"mitigation is {fix} [{ticket_id}]. After recovery, the post-incident SOP requires "
            f"updating the {svc} runbook within 24 hours [{doc_id}]."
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
    _, _, doc_id, _ = _safe_ids(rng, idx)
    budget = rng.choice((9500, 13000, 19200, 24000))
    variant = idx % 3

    if variant == 0:
        user_q = f"For Project {proj} ({svc}), what is {missing}?"
        context = (
            f"Source [{doc_id}] (NOTION): Project {proj} uses managed containers for {svc} "
            f"with an approved infrastructure allocation of ${budget:,}/month."
        )
        answer = (
            f"The retrieved workspace evidence does not contain {missing} for Project {proj} "
            f"({svc}). Source [{doc_id}] only states the ${budget:,}/month infrastructure "
            f"allocation."
        )
    elif variant == 1:
        user_q = f"Can you share {missing} from our workspace docs?"
        context = (
            f"Source [{doc_id}] (NOTION): {proj} operations runbook covers rollback checks "
            f"and on-call paging for {svc}."
        )
        answer = (
            f"I cannot answer this because the provided workspace evidence does not contain "
            f"{missing}. Source [{doc_id}] only covers rollback checks and on-call paging "
            f"for {svc}."
        )
    else:
        user_q = f"Did {missing} get approved for {proj}?"
        context = (
            f"Source [{doc_id}] (NOTION): {proj} staging readiness checklist requires "
            f"automated regression tests prior to release."
        )
        answer = (
            f"There is no verified evidence confirming {missing} for {proj}. "
            f"Source [{doc_id}] only documents staging regression test requirements."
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
    prefix = rng.choice(_REWRITE_PREFIXES)
    q_tpl, out_tpl = rng.choice(_VAGUE_QUERIES)
    user_q = f"{prefix}{q_tpl.format(proj=proj, svc=svc)}"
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
