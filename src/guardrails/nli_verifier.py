"""Layer 3 output guardrails: sentence-level NLI citation entailment and HITL payload builder."""

import math
import re
from time import perf_counter
from typing import Any, Protocol

from src.guardrails.schemas import (
    ClaimVerification,
    HITLActionRequest,
    NLIScore,
    OutputGuardrailResult,
)

_CITATION_PATTERN = re.compile(r"\[([A-Z]+-\d+(?:\s*,\s*[A-Z]+-\d+)*)\]")
_CITATION_ID_PATTERN = re.compile(r"[A-Z]+-\d+")
_TRAILING_CITATION_RE = re.compile(
    r"([.!?])\s+((?:\[[A-Z]+-\d+(?:\s*,\s*[A-Z]+-\d+)*\](?:\s+\[[A-Z]+-\d+(?:\s*,\s*[A-Z]+-\d+)*\])*))(?=\s|$)"
)
_MARKDOWN_BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
_MARKDOWN_EMPH_RE = re.compile(r"\*\*|__|`")
_EMPTY_PAREN_RE = re.compile(r"\(\s*(?:source:?\s*)?\)", re.IGNORECASE)
_CLAUSE_SPLIT_RE = re.compile(
    r"\s*(?:;\s*|,\s+(?:and|while|whereas|causing|exhausting)\s+|\s+because\s+)",
    re.IGNORECASE,
)
_ABBREVIATIONS = ("e.g.", "i.e.", "mr.", "mrs.", "ms.", "dr.", "vs.", "etc.")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "to",
        "was",
        "will",
        "with",
    }
)
_ABSTENTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bno\s+(?:verified\s+)?(?:workspace\s+)?evidence\b", re.IGNORECASE),
    re.compile(
        r"\b(?:workspace\s+evidence|provided\s+(?:workspace\s+)?(?:evidence|documents|context)"
        r"|retrieved\s+(?:workspace\s+)?(?:evidence|documents|context))"
        r"\s+(?:does|do)\s+not\s+(?:contain|include|mention|specify|provide)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:cannot|can't|could\s+not|unable\s+to)\s+(?:answer|verify|determine|find|confirm)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:no\s+matching\s+(?:records|documents|evidence)"
        r"|insufficient\s+(?:verified\s+)?evidence"
        r"|not\s+found\s+in\s+(?:the\s+)?(?:provided|retrieved|verified)"
        r"\s+(?:workspace|documents|evidence|context))\b",
        re.IGNORECASE,
    ),
)


def is_abstention_sentence(sentence: str) -> bool:
    """Return `True` when `sentence` is a legitimate safe-abstention statement."""
    cleaned = sentence.strip()
    return bool(cleaned and any(pattern.search(cleaned) for pattern in _ABSTENTION_PATTERNS))


def extract_citations(text: str) -> list[str]:
    """Extract unique inline `[SOURCE_ID]` citations in order of appearance.

    Args:
        text: Generated sentence or paragraph.

    Returns:
        Deduplicated list of source identifiers (e.g., `["JIRA-1042", "GMAIL-892"]`).
    """
    seen: set[str] = set()
    ordered: list[str] = []
    for group in _CITATION_PATTERN.findall(text):
        for match in _CITATION_ID_PATTERN.findall(group):
            if match not in seen:
                seen.add(match)
                ordered.append(match)
    return ordered


def strip_citation_tags(sentence: str) -> str:
    """Remove inline `[SOURCE_ID]` and comma-separated citation brackets before NLI scoring."""
    cleaned = _CITATION_PATTERN.sub("", sentence)
    return re.sub(r"\s+([.,!?;:])", r"\1", re.sub(r"\s{2,}", " ", cleaned)).strip()


def _normalize_hypothesis(sentence: str) -> str:
    """Strip citations, markdown formatting, and empty source parens for NLI comparison."""
    cleaned = strip_citation_tags(sentence)
    cleaned = _MARKDOWN_BULLET_RE.sub("", cleaned)
    cleaned = _MARKDOWN_EMPH_RE.sub("", cleaned)
    cleaned = _EMPTY_PAREN_RE.sub("", cleaned)
    return " ".join(cleaned.split()).strip().rstrip(".").strip()


def _split_clauses(hypothesis: str) -> list[str]:
    """Split a compound sentence into conjunctive clauses of at least 4 words each."""
    parts = [part.strip() for part in _CLAUSE_SPLIT_RE.split(hypothesis) if len(part.split()) >= 4]
    return parts if len(parts) >= 2 else [hypothesis]


def split_sentences(text: str) -> list[str]:
    """Split prose into sentences on punctuation and line breaks, preserving abbreviations.

    Args:
        text: Synthesized assistant response text.

    Returns:
        Non-empty stripped sentence strings.
    """
    sentences: list[str] = []
    for raw_line in text.splitlines():
        normalized = " ".join(raw_line.split())
        if not normalized:
            continue
        normalized = _TRAILING_CITATION_RE.sub(
            lambda match: f" {match.group(2)}{match.group(1)}", normalized
        )
        start = 0
        length = len(normalized)
        for idx, ch in enumerate(normalized):
            if ch not in ".!?":
                continue
            if idx + 1 < length and normalized[idx + 1] != " ":
                continue
            segment = normalized[start : idx + 1].strip()
            lower_seg = segment.lower()
            if ch == "." and any(lower_seg.endswith(abbr) for abbr in _ABBREVIATIONS):
                continue
            if segment:
                sentences.append(segment)
            start = idx + 1
        trailing = normalized[start:].strip()
        if trailing:
            sentences.append(trailing)
    return sentences


def _softmax(logits: list[float]) -> list[float]:
    """Compute numerically stable softmax probabilities from raw logits."""
    peak = max(logits)
    exps = [math.exp(val - peak) for val in logits]
    total = sum(exps)
    return [val / total for val in exps]


class NLIScorer(Protocol):
    """Protocol for premise-hypothesis Natural Language Inference cross-encoders."""

    def score(self, premise: str, hypothesis: str) -> NLIScore:
        """Evaluate whether `premise` entails, contradicts, or is neutral to `hypothesis`."""
        ...


class DebertaNLIScorer:
    """Lightweight ONNX Runtime `cross-encoder/nli-deberta-v3-small` NLI cross-encoder.

    Runs quantized int8 AVX2 inference directly via `onnxruntime` + `tokenizers`
    (zero PyTorch dependency, ~20ms/claim on CPU) and reads `config.json` `id2label`
    dynamically so label ordering is never assumed.
    """

    _ONNX_FILE = "onnx/model_quint8_avx2.onnx"

    def __init__(
        self,
        model_name: str = "cross-encoder/nli-deberta-v3-small",
        *,
        use_onnx_int8: bool = True,
        max_length: int = 512,
        local_files_only: bool = False,
    ) -> None:
        self.model_name = model_name
        self.use_onnx_int8 = use_onnx_int8
        self.max_length = max_length
        self.local_files_only = local_files_only
        self._session = None
        self._tokenizer = None
        self._label_map: dict[str, int] = {}
        self._input_names: set[str] = set()

    @property
    def engine_name(self) -> str:
        """Human-readable identifier surfaced in `/api/v1/health`."""
        variant = "ONNX int8" if self.use_onnx_int8 else "ONNX fp32"
        return f"{self.model_name} ({variant})"

    def _get_model(self):  # pragma: no cover - requires cached ONNX weights
        if self._session is not None and self._tokenizer is not None:
            return self._session, self._tokenizer

        import json

        import onnxruntime as ort
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer

        onnx_rel = self._ONNX_FILE if self.use_onnx_int8 else "onnx/model.onnx"
        cfg_path = hf_hub_download(
            self.model_name, "config.json", local_files_only=self.local_files_only
        )
        tok_path = hf_hub_download(
            self.model_name, "tokenizer.json", local_files_only=self.local_files_only
        )
        mdl_path = hf_hub_download(
            self.model_name, onnx_rel, local_files_only=self.local_files_only
        )

        with open(cfg_path, encoding="utf-8") as handle:
            mapping = json.load(handle).get("id2label") or {
                "0": "contradiction",
                "1": "entailment",
                "2": "neutral",
            }
        self._label_map = {str(label).lower(): int(idx) for idx, label in mapping.items()}

        tokenizer = Tokenizer.from_file(tok_path)
        tokenizer.enable_truncation(max_length=self.max_length)
        session = ort.InferenceSession(mdl_path, providers=["CPUExecutionProvider"])
        self._input_names = {inp.name for inp in session.get_inputs()}
        self._tokenizer = tokenizer
        self._session = session
        return session, tokenizer

    def score(self, premise: str, hypothesis: str) -> NLIScore:  # pragma: no cover
        """Run DeBERTa ONNX NLI inference on a single `(premise, hypothesis)` pair."""
        import numpy as np

        session, tokenizer = self._get_model()
        encoded = tokenizer.encode(premise, hypothesis)
        feeds: dict[str, Any] = {
            "input_ids": np.asarray([encoded.ids], dtype=np.int64),
            "attention_mask": np.asarray([encoded.attention_mask], dtype=np.int64),
        }
        if "token_type_ids" in self._input_names:
            feeds["token_type_ids"] = np.asarray([encoded.type_ids], dtype=np.int64)

        raw_logits = [float(x) for x in session.run(None, feeds)[0][0]]
        probs = _softmax(raw_logits)
        return NLIScore(
            entailment=round(probs[self._label_map.get("entailment", 1)], 4),
            neutral=round(probs[self._label_map.get("neutral", 2)], 4),
            contradiction=round(probs[self._label_map.get("contradiction", 0)], 4),
        )


class TokenOverlapNLIScorer:
    """Lightweight deterministic fallback scorer for fast offline tests.

    Note:
        Production evaluations should inject `DebertaNLIScorer` for true neural
        entailment and contradiction detection.
    """

    def score(self, premise: str, hypothesis: str) -> NLIScore:
        """Estimate entailment from content-token recall against `premise`."""
        token_re = re.compile(r"[a-z0-9]+(?:[-:][a-z0-9]+)*")
        hyp_tokens = [t for t in token_re.findall(hypothesis.lower()) if t not in _STOPWORDS]
        prem_tokens = set(token_re.findall(premise.lower()))
        if not hyp_tokens:
            return NLIScore(entailment=0.0, neutral=1.0, contradiction=0.0)
        matched = sum(1 for tok in hyp_tokens if tok in prem_tokens)
        recall = matched / len(hyp_tokens)
        entailment = min(1.0, recall)
        contradiction = 0.0 if recall >= 0.3 else round(1.0 - recall, 4)
        neutral = max(0.0, 1.0 - entailment - contradiction)
        return NLIScore(
            entailment=round(entailment, 4),
            neutral=round(neutral, 4),
            contradiction=round(contradiction, 4),
        )


class OutputCitationVerifier:
    """Layer 3 verifier ensuring every cited sentence is entailed by its source."""

    def __init__(
        self,
        scorer: NLIScorer,
        *,
        entailment_threshold: float = 0.95,
        max_contradiction: float = 0.25,
        strip_uncited: bool = False,
        preserve_abstentions: bool = True,
    ) -> None:
        """Initialize the output verifier.

        Args:
            scorer: NLI scorer implementing the `NLIScorer` protocol.
            entailment_threshold: Minimum entailment probability to keep a cited claim.
            max_contradiction: Maximum allowed contradiction probability before stripping.
            strip_uncited: When `True`, drops sentences without inline `[SOURCE_ID]` tags.
            preserve_abstentions: When `True`, keeps legitimate un-cited safe abstentions
                even when `strip_uncited=True`.

        Raises:
            ValueError: If thresholds lie outside `[0.0, 1.0]`.
        """
        if not 0.0 <= entailment_threshold <= 1.0:
            raise ValueError(
                f"entailment_threshold must be in [0.0, 1.0], got {entailment_threshold}."
            )
        if not 0.0 <= max_contradiction <= 1.0:
            raise ValueError(f"max_contradiction must be in [0.0, 1.0], got {max_contradiction}.")
        self.scorer = scorer
        self.entailment_threshold = entailment_threshold
        self.max_contradiction = max_contradiction
        self.strip_uncited = strip_uncited
        self.preserve_abstentions = preserve_abstentions

    def _score_hypothesis(
        self,
        hypothesis: str,
        valid_sources: list[str],
        sources_by_id: dict[str, str],
    ) -> tuple[NLIScore, str]:
        """Score a single normalized hypothesis against cited chunks, exact sentences, and union."""
        best_source_id = valid_sources[0]
        best_score = NLIScore(entailment=0.0, neutral=1.0, contradiction=0.0)
        for source_id in valid_sources:
            candidate = self.scorer.score(sources_by_id[source_id], hypothesis)
            if candidate.entailment > best_score.entailment:
                best_score = candidate
                best_source_id = source_id

        # Mitigate DeBERTa-v3-small int8 under-scoring on verbatim sentences and
        # whole-chunk attention dilution when the initial chunk score falls below gate.
        if best_score.entailment < self.entailment_threshold:
            hyp_lower = hypothesis.lower()
            # 1. Exact normalized whole-sentence grounding (immune to negation slicing).
            for source_id in valid_sources:
                for premise_sentence in split_sentences(sources_by_id[source_id]):
                    if _normalize_hypothesis(premise_sentence).lower() == hyp_lower:
                        return (
                            NLIScore(entailment=1.0, neutral=0.0, contradiction=0.0),
                            source_id,
                        )
            # 2. Individual premise-sentence fallback.
            for source_id in valid_sources:
                sub_sentences = [
                    _normalize_hypothesis(part)
                    for part in split_sentences(sources_by_id[source_id])
                ]
                if len(sub_sentences) <= 1:
                    continue
                for premise_sentence in sub_sentences:
                    if not premise_sentence:
                        continue
                    candidate = self.scorer.score(premise_sentence, hypothesis)
                    if candidate.entailment > best_score.entailment:
                        best_score = candidate
                        best_source_id = source_id
                    if (
                        best_score.entailment >= self.entailment_threshold
                        and best_score.contradiction < self.max_contradiction
                    ):
                        break
                if (
                    best_score.entailment >= self.entailment_threshold
                    and best_score.contradiction < self.max_contradiction
                ):
                    break

        # 3. Concatenated union premise for multi-source complementary facts.
        if len(valid_sources) > 1 and best_score.entailment < self.entailment_threshold:
            union_premise = "\n\n".join(sources_by_id[sid] for sid in valid_sources)
            union_candidate = self.scorer.score(union_premise, hypothesis)
            if union_candidate.entailment > best_score.entailment:
                best_score = union_candidate
                best_source_id = valid_sources[0]

        return best_score, best_source_id

    def verify(
        self,
        response_text: str,
        sources_by_id: dict[str, str],
    ) -> OutputGuardrailResult:
        """Verify every sentence of `response_text` against `sources_by_id`.

        Args:
            response_text: Synthesized assistant output containing inline `[SOURCE_ID]` tags.
            sources_by_id: Mapping of source ID (e.g. `JIRA-1042`) to source passage text.

        Returns:
            `OutputGuardrailResult` containing filtered verified prose and per-claim audit.
        """
        start_time = perf_counter()
        sentences = split_sentences(response_text)
        claims: list[ClaimVerification] = []
        kept_sentences: list[str] = []
        cited_scores: list[float] = []
        stripped_count = 0

        for sentence in sentences:
            citations = extract_citations(sentence)
            if not citations:
                is_safe_abstention = self.preserve_abstentions and is_abstention_sentence(sentence)
                should_strip = self.strip_uncited and not is_safe_abstention
                status = "STRIPPED" if should_strip else "UNCITED"
                if is_safe_abstention:
                    reason = "Safe abstention statement preserved without citation."
                elif should_strip:
                    reason = "Un-cited factual claim stripped (no inline citation tag present)."
                else:
                    reason = "No inline citation tag present."
                claims.append(
                    ClaimVerification(
                        sentence=sentence,
                        citations=[],
                        status=status,
                        reason=reason,
                    )
                )
                if should_strip:
                    stripped_count += 1
                else:
                    kept_sentences.append(sentence)
                continue

            valid_sources = [cid for cid in citations if cid in sources_by_id]
            if not valid_sources:
                stripped_count += 1
                cited_scores.append(0.0)
                claims.append(
                    ClaimVerification(
                        sentence=sentence,
                        citations=citations,
                        status="STRIPPED",
                        entailment_score=0.0,
                        contradiction_score=0.0,
                        reason="Cited source ID not found in retrieved context.",
                    )
                )
                continue

            hypothesis = _normalize_hypothesis(sentence)
            if not hypothesis:
                stripped_count += 1
                cited_scores.append(0.0)
                claims.append(
                    ClaimVerification(
                        sentence=sentence,
                        citations=citations,
                        status="STRIPPED",
                        entailment_score=0.0,
                        contradiction_score=0.0,
                        reason="Empty claim text after stripping citation tags.",
                    )
                )
                continue

            clauses = _split_clauses(hypothesis)
            if len(valid_sources) > 1 and len(clauses) >= 2:
                # Multi-source compound safety guard: every clause must be entailed
                # independently so a true clause cannot mask a contradicted one.
                clause_results = [
                    self._score_hypothesis(clause, valid_sources, sources_by_id)
                    for clause in clauses
                ]
                weakest_score, weakest_source = min(
                    clause_results, key=lambda pair: pair[0].entailment
                )
                min_entailment = round(weakest_score.entailment, 4)
                max_contradiction = round(
                    max(score.contradiction for score, _ in clause_results), 4
                )
                neutral = round(max(0.0, min(1.0, 1.0 - min_entailment - max_contradiction)), 4)
                best_score = NLIScore(
                    entailment=min_entailment,
                    neutral=neutral,
                    contradiction=max_contradiction,
                )
                best_source_id = weakest_source
            else:
                best_score, best_source_id = self._score_hypothesis(
                    hypothesis, valid_sources, sources_by_id
                )
                if len(clauses) >= 2 and (
                    best_score.entailment < self.entailment_threshold
                    or best_score.contradiction >= self.max_contradiction
                ):
                    clause_results = [
                        self._score_hypothesis(clause, valid_sources, sources_by_id)
                        for clause in clauses
                    ]
                    weakest_score, weakest_source = min(
                        clause_results, key=lambda pair: pair[0].entailment
                    )
                    min_entailment = round(weakest_score.entailment, 4)
                    max_contradiction = round(
                        max(score.contradiction for score, _ in clause_results), 4
                    )
                    if (
                        min_entailment >= self.entailment_threshold
                        and max_contradiction < self.max_contradiction
                    ):
                        neutral = round(
                            max(0.0, min(1.0, 1.0 - min_entailment - max_contradiction)), 4
                        )
                        best_score = NLIScore(
                            entailment=min_entailment,
                            neutral=neutral,
                            contradiction=max_contradiction,
                        )
                        best_source_id = weakest_source

            cited_scores.append(best_score.entailment)
            is_entailed = (
                best_score.entailment >= self.entailment_threshold
                and best_score.contradiction < self.max_contradiction
            )
            if is_entailed:
                kept_sentences.append(sentence)
                claims.append(
                    ClaimVerification(
                        sentence=sentence,
                        citations=citations,
                        status="PASSED",
                        best_source_id=best_source_id,
                        entailment_score=round(best_score.entailment, 4),
                        contradiction_score=round(best_score.contradiction, 4),
                        reason="Entailed by cited source.",
                    )
                )
            else:
                stripped_count += 1
                claims.append(
                    ClaimVerification(
                        sentence=sentence,
                        citations=citations,
                        status="STRIPPED",
                        best_source_id=best_source_id,
                        entailment_score=round(best_score.entailment, 4),
                        contradiction_score=round(best_score.contradiction, 4),
                        reason=(
                            f"Below entailment gate ({best_score.entailment:.2f} < "
                            f"{self.entailment_threshold:.2f}) or contradiction detected."
                        ),
                    )
                )

        avg_entailment = (
            sum(cited_scores) / len(cited_scores)
            if cited_scores
            else (0.0 if stripped_count > 0 else 1.0)
        )
        elapsed_ms = round((perf_counter() - start_time) * 1000.0, 2)

        return OutputGuardrailResult(
            passed=stripped_count == 0,
            verified_text=" ".join(kept_sentences).strip(),
            average_entailment=round(avg_entailment, 4),
            threshold=self.entailment_threshold,
            claims=claims,
            stripped_count=stripped_count,
            latency_ms=elapsed_ms,
        )


def build_hitl_approval_payload(
    tool_name: str,
    target_id: str,
    before_state: dict[str, Any],
    proposed_state: dict[str, Any],
    reason: str,
) -> HITLActionRequest:
    """Build a structured HITL approval payload for LangGraph `interrupt()`.

    Args:
        tool_name: Mutating MCP tool name (e.g., `jira_transition_issue`).
        target_id: Identifier of the affected external resource (e.g., `JIRA-1042`).
        before_state: Current state snapshot prior to mutation.
        proposed_state: Proposed changes requiring human approval.
        reason: Concise explanation shown to the human reviewer.

    Returns:
        Validated `HITLActionRequest`.
    """
    return HITLActionRequest(
        tool_name=tool_name,
        target_id=target_id,
        before_state=before_state,
        proposed_state=proposed_state,
        reason=reason,
    )
