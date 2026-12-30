"""Unit tests for Layer 3 sentence splitting, citation NLI verification, and HITL helper."""

import pytest

from src.guardrails.nli_verifier import (
    DebertaNLIScorer,
    OutputCitationVerifier,
    TokenOverlapNLIScorer,
    build_hitl_approval_payload,
    extract_citations,
    is_abstention_sentence,
    split_sentences,
    strip_citation_tags,
)
from src.guardrails.schemas import NLIScore


class _FakeNLIScorer:
    """Deterministic scorer controlling entailment/contradiction by keyword."""

    def score(self, premise: str, hypothesis: str) -> NLIScore:
        lower = hypothesis.lower()
        if "migration script 042" in lower:
            return NLIScore(entailment=0.982, neutral=0.017, contradiction=0.001)
        if "16:00 utc" in lower:
            return NLIScore(entailment=0.965, neutral=0.033, contradiction=0.002)
        if "rebooted at 2 am" in lower:
            return NLIScore(entailment=0.08, neutral=0.05, contradiction=0.87)
        return NLIScore(entailment=0.50, neutral=0.40, contradiction=0.10)


def test_split_sentences_handles_versions_and_abbreviations() -> None:
    """Keep version numbers, times, and abbreviations intact during sentence splitting."""
    text = (
        "Release v2.1 is delayed, e.g. due to lock timeout at 16:00 UTC [JIRA-1042]. "
        "Patch passed staging-2 validation [GMAIL-892]."
    )
    parts = split_sentences(text)
    assert len(parts) == 2
    assert "v2.1" in parts[0]
    assert "e.g." in parts[0]
    assert extract_citations(parts[0]) == ["JIRA-1042"]
    assert strip_citation_tags(parts[0]) == (
        "Release v2.1 is delayed, e.g. due to lock timeout at 16:00 UTC."
    )


def test_output_verifier_passes_entailed_and_strips_hallucinated_claims() -> None:
    """Retain entailed claims (>=0.95) and strip contradicted or fabricated citations."""
    sources = {
        "JIRA-1042": "Migration script 042 fails to acquire lock on users table.",
        "GMAIL-892": "We will execute the production migration at 16:00 UTC today.",
    }
    response = (
        "Migration script 042 fails to acquire lock on users table [JIRA-1042]. "
        "The DBA team deploys the fix at 16:00 UTC [GMAIL-892]. "
        "The cluster rebooted at 2 AM [JIRA-1042]. "
        "A phantom ticket caused downtime [JIRA-9999]."
    )
    verifier = OutputCitationVerifier(scorer=_FakeNLIScorer(), entailment_threshold=0.95)
    result = verifier.verify(response, sources)

    assert result.passed is False
    assert result.stripped_count == 2
    assert "Migration script 042" in result.verified_text
    assert "16:00 UTC" in result.verified_text
    assert "rebooted at 2 AM" not in result.verified_text
    assert "JIRA-9999" not in result.verified_text

    statuses = [claim.status for claim in result.claims]
    assert statuses == ["PASSED", "PASSED", "STRIPPED", "STRIPPED"]


def test_output_verifier_passes_clean_response_and_handles_uncited() -> None:
    """Return `passed=True` when all cited claims meet threshold."""
    sources = {"JIRA-1042": "Migration script 042 fails to acquire lock."}
    response = "Here is the summary. Migration script 042 fails to acquire lock [JIRA-1042]."
    verifier = OutputCitationVerifier(scorer=_FakeNLIScorer(), entailment_threshold=0.95)
    res = verifier.verify(response, sources)
    assert res.passed is True
    assert res.stripped_count == 0
    assert res.average_entailment == pytest.approx(0.982)
    assert "Here is the summary." in res.verified_text

    strict_uncited = OutputCitationVerifier(
        scorer=_FakeNLIScorer(), entailment_threshold=0.95, strip_uncited=True
    )
    res_strict = strict_uncited.verify(response, sources)
    assert res_strict.passed is False
    assert "Here is the summary." not in res_strict.verified_text


def test_token_overlap_fallback_scorer() -> None:
    """Verify deterministic fallback scorer yields high score on grounded claim."""
    scorer = TokenOverlapNLIScorer()
    premise = "Migration script 042 fails to acquire lock on users table."
    good = scorer.score(premise, "Migration script 042 fails lock users table.")
    assert good.entailment == 1.0
    assert good.contradiction == 0.0

    bad = scorer.score(premise, "Quantum satellites launched from Mars yesterday.")
    assert bad.entailment == 0.0
    assert bad.contradiction > 0.5


def test_build_hitl_approval_payload_and_threshold_validation() -> None:
    """Construct valid HITL payload and reject invalid thresholds."""
    payload = build_hitl_approval_payload(
        tool_name="jira_transition_issue",
        target_id="JIRA-1042",
        before_state={"status": "In Progress"},
        proposed_state={"status": "Escalated / Blocked"},
        reason="P0 Postgres lock timeout blocking Apollo v2.1.",
    )
    assert payload.tool_name == "jira_transition_issue"
    assert payload.target_id == "JIRA-1042"
    assert payload.proposed_state["status"] == "Escalated / Blocked"

    with pytest.raises(ValueError, match="entailment_threshold"):
        OutputCitationVerifier(scorer=_FakeNLIScorer(), entailment_threshold=1.2)
    with pytest.raises(ValueError, match="max_contradiction"):
        OutputCitationVerifier(scorer=_FakeNLIScorer(), max_contradiction=-0.1)


def test_deberta_nli_scorer_engine_name() -> None:
    """DeBERTa ONNX scorer exposes descriptive engine metadata without loading weights."""
    scorer = DebertaNLIScorer(use_onnx_int8=True, local_files_only=True)
    assert "nli-deberta-v3-small" in scorer.engine_name
    assert "ONNX int8" in scorer.engine_name


def test_output_verifier_accepts_multi_citation_union_and_rejects_fabricated() -> None:
    """Multi-source claims pass when the union of cited chunks entails both facts."""
    verifier = OutputCitationVerifier(scorer=TokenOverlapNLIScorer(), entailment_threshold=0.80)
    sources = {
        "JIRA-1042": "Migration script 042 fails table lock on users table.",
        "GMAIL-892": "DBA team will deploy the patch at 16:00 UTC today.",
    }
    response = (
        "Migration script 042 fails table lock and DBA team will deploy at 16:00 UTC today "
        "[JIRA-1042] [GMAIL-892]. "
        "Mars servers crashed at 23:59 UTC next year [JIRA-1042] [GMAIL-892]."
    )
    report = verifier.verify(response, sources)
    assert report.stripped_count == 1
    assert "16:00 UTC today" in report.verified_text
    assert "Mars servers" not in report.verified_text


def test_output_verifier_uses_sentence_level_premise_fallback() -> None:
    """When full chunk dilutes a scorer, matching an individual sentence rescues valid claims."""

    class _LengthSensitiveScorer:
        def score(self, premise: str, hypothesis: str) -> NLIScore:
            if len(premise) > 90:
                return NLIScore(entailment=0.20, neutral=0.75, contradiction=0.05)
            if "$18,500/month" in premise and "$18,500/month" in hypothesis:
                return NLIScore(entailment=0.99, neutral=0.005, contradiction=0.005)
            return NLIScore(entailment=0.01, neutral=0.01, contradiction=0.98)

    verifier = OutputCitationVerifier(scorer=_LengthSensitiveScorer(), entailment_threshold=0.95)
    sources = {
        "NOTION-08": (
            "All Apollo production clusters must stay inside Q4 FinOps allocations. "
            "The approved Q4 cloud infrastructure cap is $18,500/month. "
            "Overage alerts fire automatically at 85% utilization."
        )
    }
    report = verifier.verify(
        "The approved Q4 cloud infrastructure cap is $18,500/month [NOTION-08]. "
        "The approved Q4 cloud infrastructure cap is $95,000/month [NOTION-08].",
        sources,
    )
    assert report.stripped_count == 1
    assert "$18,500/month" in report.verified_text
    assert "$95,000/month" not in report.verified_text


def test_extract_and_verify_comma_separated_multi_citations_and_markdown() -> None:
    """Comma-separated `[A-1, B-2]` tags and markdown bullets verify without dropping IDs."""
    from src.guardrails.nli_verifier import extract_citations, split_sentences

    assert extract_citations("Cap is $18,500 [NOTION-08, GMAIL-901].") == [
        "NOTION-08",
        "GMAIL-901",
    ]
    assert split_sentences("Summary:\n\n* **JIRA-1048** is blocked [JIRA-1048].") == [
        "Summary:",
        "* **JIRA-1048** is blocked [JIRA-1048].",
    ]

    verifier = OutputCitationVerifier(scorer=TokenOverlapNLIScorer(), entailment_threshold=0.80)
    sources = {
        "NOTION-08": "Approved Q4 cloud cap is $18,500/month for Apollo.",
        "GMAIL-901": "Finance signed off on the Q4 cloud cap.",
    }
    report = verifier.verify(
        "* **Approved Q4 cloud cap** is $18,500/month for Apollo [NOTION-08, GMAIL-901].",
        sources,
    )
    assert report.passed is True
    assert report.stripped_count == 0
    assert report.claims[0].citations == ["NOTION-08", "GMAIL-901"]


def test_split_sentences_reattaches_trailing_citations_and_keeps_hallucinations_stripped() -> None:
    """Orphan trailing citations re-attach before punctuation without weakening NLI gates."""
    single = split_sentences("The timeout is '2s'. [NOTION-19]")
    assert single == ["The timeout is '2s' [NOTION-19]."]
    assert extract_citations(single[0]) == ["NOTION-19"]

    multi = split_sentences("See NOTION-15. [JIRA-1042] [GMAIL-892]")
    assert multi == ["See NOTION-15 [JIRA-1042] [GMAIL-892]."]
    assert extract_citations(multi[0]) == ["JIRA-1042", "GMAIL-892"]

    two = split_sentences("First fact. [JIRA-1042] Second fact [GMAIL-892].")
    assert two == ["First fact [JIRA-1042].", "Second fact [GMAIL-892]."]

    verifier = OutputCitationVerifier(scorer=TokenOverlapNLIScorer(), entailment_threshold=0.80)
    sources = {"NOTION-08": "Approved Q4 cloud cap is $18,500/month for Apollo."}
    bad = verifier.verify("Budget is $95,000. [NOTION-08]", sources)
    assert bad.passed is False
    assert bad.stripped_count == 1
    assert "$95,000" not in bad.verified_text

    good = verifier.verify(
        "Approved Q4 cloud cap is $18,500/month for Apollo. [NOTION-08]", sources
    )
    assert good.passed is True
    assert good.stripped_count == 0


def test_is_abstention_sentence_distinguishes_refusals_from_claims() -> None:
    """Detect legitimate un-cited safe abstentions without matching factual claims."""
    assert is_abstention_sentence(
        "The verified workspace evidence does not contain the specific information about "
        "the Kubernetes GPU node count in our Tokyo production cluster."
    )
    assert is_abstention_sentence(
        "I cannot answer this because the provided workspace evidence does not contain "
        "the requested information."
    )
    assert is_abstention_sentence("No matching records found.")

    assert not is_abstention_sentence(
        "The deployment rollback window length in minutes for Apollo v2.1 is 4 hours (16:00 UTC)."
    )
    assert not is_abstention_sentence("Here is the summary.")
    assert not is_abstention_sentence(
        "summarizes the release sign-off email, stating that release readiness is gated "
        "by these two issues."
    )


def test_output_verifier_strips_uncited_facts_and_preserves_abstentions() -> None:
    """Smart `strip_uncited=True` drops un-cited facts/fragments while keeping clean refusals."""
    verifier = OutputCitationVerifier(
        scorer=_FakeNLIScorer(),
        entailment_threshold=0.95,
        strip_uncited=True,
    )

    # Un-cited factual claim (Q-045 regression) is stripped with average_entailment=0.0
    q045_res = verifier.verify(
        "The deployment rollback window length in minutes for Apollo v2.1 is 4 hours (16:00 UTC).",
        {},
    )
    assert q045_res.passed is False
    assert q045_res.stripped_count == 1
    assert q045_res.average_entailment == 0.0
    assert q045_res.verified_text == ""
    assert q045_res.claims[0].status == "STRIPPED"

    # Un-cited dangling fragment (Q-017 regression) is stripped while cited sentence passes
    q017_res = verifier.verify(
        "Migration script 042 fails to acquire lock on users table [JIRA-1042]. "
        "summarizes the release sign-off email, stating that release readiness is gated "
        "by these two issues.",
        {"JIRA-1042": "Migration script 042 fails to acquire lock on users table."},
    )
    assert q017_res.passed is False
    assert q017_res.stripped_count == 1
    assert "Migration script 042" in q017_res.verified_text
    assert "summarizes the release sign-off email" not in q017_res.verified_text

    # Legitimate un-cited abstention (Q-037) is preserved cleanly
    abstention = (
        "The verified workspace evidence does not contain the specific information about "
        "the Kubernetes GPU node count in our Tokyo production cluster."
    )
    q037_res = verifier.verify(abstention, {})
    assert q037_res.passed is True
    assert q037_res.stripped_count == 0
    assert q037_res.average_entailment == 1.0
    assert q037_res.verified_text == abstention
    assert q037_res.claims[0].status == "UNCITED"

    # Disabling preserve_abstentions strips even clean abstentions
    strict_no_allowlist = OutputCitationVerifier(
        scorer=_FakeNLIScorer(),
        entailment_threshold=0.95,
        strip_uncited=True,
        preserve_abstentions=False,
    )
    stripped_abst = strict_no_allowlist.verify(abstention, {})
    assert stripped_abst.passed is False
    assert stripped_abst.stripped_count == 1
    assert stripped_abst.average_entailment == 0.0
    assert stripped_abst.verified_text == ""


def test_verbatim_whole_sentence_grounding_rejects_mutations_and_negation_slices() -> None:
    """Exact normalized sentence match rescues int8 under-scores without allowing edits."""

    class _UnderScoringInt8Sim:
        def score(self, premise: str, hypothesis: str) -> NLIScore:
            if "80 idle" in hypothesis and "80 idle" in premise:
                return NLIScore(entailment=0.91, neutral=0.07, contradiction=0.02)
            if "64ms" in hypothesis and "64ms" in premise:
                return NLIScore(entailment=0.91, neutral=0.07, contradiction=0.02)
            return NLIScore(entailment=0.05, neutral=0.10, contradiction=0.85)

    verifier = OutputCitationVerifier(scorer=_UnderScoringInt8Sim(), entailment_threshold=0.95)
    sources = {
        "JIRA-1051": (
            "[JIRA-1051] PgBouncer saturation.\n"
            "Nightly Notion sync worker opens 80 idle-in-transaction connections.\n"
            "We do NOT recommend reducing concurrency to 16."
        ),
        "JIRA-1064": (
            "[JIRA-1064] Audit latency.\n"
            "- Semantic cache hit returns verified response in 64ms with 0 cloud API calls."
        ),
    }

    ok_1051 = verifier.verify(
        "Nightly Notion sync worker opens 80 idle-in-transaction connections [JIRA-1051].",
        sources,
    )
    assert ok_1051.passed is True
    assert ok_1051.claims[0].entailment_score == 1.0

    # Leading markdown bullet in source normalizes cleanly for exact match
    ok_1064 = verifier.verify(
        "Semantic cache hit returns verified response in 64ms with 0 cloud API calls [JIRA-1064].",
        sources,
    )
    assert ok_1064.passed is True
    assert ok_1064.claims[0].entailment_score == 1.0

    # Mutated number must NOT match verbatim and stays stripped
    bad_num = verifier.verify(
        "Nightly Notion sync worker opens 40 idle-in-transaction connections [JIRA-1051].",
        sources,
    )
    assert bad_num.passed is False
    assert bad_num.stripped_count == 1

    # Slicing off a negation prefix must NOT match whole-sentence equality and stays stripped
    bad_neg = verifier.verify("reducing concurrency to 16 [JIRA-1051].", sources)
    assert bad_neg.passed is False
    assert bad_neg.stripped_count == 1


def test_empty_parenthetical_source_cleanup_passes_verification() -> None:
    """Empty `(Source [ID])` wrapper left after stripping tags cleans up cleanly."""
    from src.guardrails.nli_verifier import _normalize_hypothesis

    cleaned = _normalize_hypothesis(
        "Every claim must achieve entailment >= 0.95 (Source [NOTION-22])."
    )
    assert cleaned == "Every claim must achieve entailment >= 0.95"
    assert "(Source" not in cleaned


def test_multi_source_conjunctive_guard_catches_half_true_half_lie() -> None:
    """Multi-source compound claims require EVERY clause to be entailed independently."""

    class _HalfTrueMaskingScorer:
        def score(self, premise: str, hypothesis: str) -> NLIScore:
            hyp = hypothesis.lower()
            if "migration at 16:00 utc" in hyp and "budget cap" in hyp:
                # Simulates DeBERTa scoring whole compound claim too high (0.92)
                return NLIScore(entailment=0.92, neutral=0.06, contradiction=0.02)
            if "migration at 16:00 utc" in hyp and "16:00 utc" in premise.lower():
                return NLIScore(entailment=0.98, neutral=0.01, contradiction=0.01)
            if "budget cap is $18,500" in hyp and "$18,500" in premise.lower():
                return NLIScore(entailment=0.98, neutral=0.01, contradiction=0.01)
            if "budget cap is $95,000" in hyp:
                return NLIScore(entailment=0.001, neutral=0.009, contradiction=0.99)
            return NLIScore(entailment=0.05, neutral=0.10, contradiction=0.85)

    sources = {
        "GMAIL-892": "DBA team runs the production migration at 16:00 UTC today.",
        "NOTION-08": "The approved Q4 budget cap is $18,500/month.",
    }
    verifier = OutputCitationVerifier(scorer=_HalfTrueMaskingScorer(), entailment_threshold=0.95)

    half_lie = verifier.verify(
        "The DBA team runs the migration at 16:00 UTC today, "
        "and the budget cap is $95,000/month [GMAIL-892] [NOTION-08].",
        sources,
    )
    assert half_lie.passed is False
    assert half_lie.stripped_count == 1
    assert half_lie.claims[0].entailment_score <= 0.01
    assert half_lie.claims[0].contradiction_score >= 0.95

    both_true = verifier.verify(
        "The DBA team runs the migration at 16:00 UTC today, "
        "and the budget cap is $18,500/month [GMAIL-892] [NOTION-08].",
        sources,
    )
    assert both_true.passed is True
    assert both_true.stripped_count == 0
    assert both_true.claims[0].entailment_score >= 0.98


def test_single_source_conjunctive_clause_rescue_and_rejection() -> None:
    """Single-source compound claim rescues only when ALL atomic clauses clear 0.95."""

    class _ClauseScorer:
        def score(self, premise: str, hypothesis: str) -> NLIScore:
            hyp = hypothesis.lower()
            if "causing" in hyp:
                return NLIScore(entailment=0.90, neutral=0.08, contradiction=0.02)
            if "policy is misconfigured to noeviction" in hyp:
                return NLIScore(entailment=0.98, neutral=0.01, contradiction=0.01)
            if "pods oomkill after 6 hours" in hyp:
                return NLIScore(entailment=0.98, neutral=0.01, contradiction=0.01)
            if "pods oomkill after 24 hours" in hyp:
                return NLIScore(entailment=0.02, neutral=0.03, contradiction=0.95)
            return NLIScore(entailment=0.10, neutral=0.80, contradiction=0.10)

    sources = {"JIRA-1048": "Redis policy is noeviction; auth pods OOMKill after 6 hours."}
    verifier = OutputCitationVerifier(scorer=_ClauseScorer(), entailment_threshold=0.95)

    good = verifier.verify(
        "Redis session cache policy is misconfigured to noeviction, "
        "causing auth pods OOMKill after 6 hours [JIRA-1048].",
        sources,
    )
    assert good.passed is True
    assert good.claims[0].entailment_score >= 0.98

    bad = verifier.verify(
        "Redis session cache policy is misconfigured to noeviction, "
        "causing auth pods OOMKill after 24 hours [JIRA-1048].",
        sources,
    )
    assert bad.passed is False
    assert bad.stripped_count == 1
