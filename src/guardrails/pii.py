"""PII detection and redaction with optional Microsoft Presidio + regex engine.

Preserves internal workspace identifiers such as `JIRA-1042`, `GMAIL-892`, and
`NOTION-08` so ticket/citation matching is never corrupted by phone/ID masking.
"""

import logging
import re
from time import perf_counter

from src.guardrails.schemas import PIIRedactionResult, RedactedEntity

logger = logging.getLogger(__name__)

_DEFAULT_ENTITIES = ("EMAIL_ADDRESS", "PHONE_NUMBER", "US_SSN", "CREDIT_CARD", "API_KEY")

_PLACEHOLDERS: dict[str, str] = {
    "EMAIL_ADDRESS": "[EMAIL]",
    "PHONE_NUMBER": "[PHONE]",
    "US_SSN": "[SSN]",
    "CREDIT_CARD": "[CREDIT_CARD]",
    "API_KEY": "[API_KEY]",
}

_REGEX_PATTERNS: dict[str, re.Pattern[str]] = {
    "EMAIL_ADDRESS": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "API_KEY": re.compile(
        r"\b(?:sk-[A-Za-z0-9_-]{12,}|gsk_[A-Za-z0-9]{12,}|AIzaSy[A-Za-z0-9_-]{12,}"
        r"|lsv2_pt_[A-Za-z0-9_-]{12,}|secret_[A-Za-z0-9_-]{12,})\b"
    ),
    "US_SSN": re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b"),
    "CREDIT_CARD": re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
    # Matches international/local phones with >= 10 digits, avoiding short ticket IDs
    "PHONE_NUMBER": re.compile(
        r"(?<!\w)(?:\+\d{1,3}[\s-]?)?(?:\(\d{2,4}\)[\s-]?)?\d{3,5}[\s-]?\d{3,5}[\s-]?\d{2,5}(?!\w)"
    ),
}

# Identifiers that must never be masked even if they resemble numeric sequences
_PROTECTED_ID_PATTERN = re.compile(r"\b(?:JIRA|GMAIL|NOTION|PROJ|APOLLO|MERIDIAN)-\d+\b", re.I)


def _passes_luhn(digits: str) -> bool:
    """Validate candidate credit card numbers using the Luhn checksum algorithm."""
    nums = [int(ch) for ch in digits if ch.isdigit()]
    if len(nums) != 16:
        return False
    checksum = 0
    for idx, val in enumerate(reversed(nums)):
        if idx % 2 == 1:
            val *= 2
            if val > 9:
                val -= 9
        checksum += val
    return checksum % 10 == 0


def _count_digits(value: str) -> int:
    """Return number of ASCII digits contained in `value`."""
    return sum(1 for ch in value if ch.isdigit())


def _is_valid_match(entity_type: str, value: str) -> bool:
    """Apply entity-specific precision filters to minimize false positives."""
    if _PROTECTED_ID_PATTERN.fullmatch(value.strip()):
        return False
    if entity_type == "CREDIT_CARD":
        return _passes_luhn(value)
    if entity_type == "PHONE_NUMBER":
        digits = _count_digits(value)
        return 10 <= digits <= 15
    return True


def _resolve_overlaps(candidates: list[RedactedEntity]) -> list[RedactedEntity]:
    """Select non-overlapping spans, preferring longer matches on conflicts."""
    ordered = sorted(
        candidates,
        key=lambda e: (e.start, -(e.end - e.start)),
    )
    selected: list[RedactedEntity] = []
    for entity in ordered:
        if selected and entity.start < selected[-1].end:
            continue
        selected.append(entity)
    return selected


def _assign_numbered_placeholders(
    selected: list[RedactedEntity],
    value_map: dict[tuple[str, str], str],
) -> list[RedactedEntity]:
    """Assign deterministic per-entity-type numbered placeholders preserving coreference."""
    assigned: list[RedactedEntity] = []
    for entity in selected:
        canonical = (
            entity.original_value.strip().lower()
            if entity.entity_type == "EMAIL_ADDRESS"
            else entity.original_value.strip()
        )
        key = (entity.entity_type, canonical)
        if key not in value_map:
            base = _PLACEHOLDERS.get(entity.entity_type, f"[{entity.entity_type}]").strip("[]")
            next_idx = (
                sum(1 for existing_type, _ in value_map if existing_type == entity.entity_type) + 1
            )
            value_map[key] = f"[{base}_{next_idx}]"
        assigned.append(entity.model_copy(update={"placeholder": value_map[key]}))
    return assigned


class PIIRedactor:
    """Redacts sensitive PII entities with optional Presidio NLP backing.

    When `use_presidio=True` and `presidio-analyzer` is installed, merges
    Presidio detections with high-precision regex recognizers (especially for
    API keys and Indian/international phone numbers). Falls back cleanly to
    deterministic regex mode when Presidio is unavailable.
    """

    def __init__(
        self,
        entities: list[str] | None = None,
        *,
        use_presidio: bool = False,
        numbered_placeholders: bool = False,
    ) -> None:
        """Initialize the PII redactor.

        Args:
            entities: Entity identifiers to detect and mask.
            use_presidio: Attempt to load Microsoft Presidio analyzer if installed.
            numbered_placeholders: Emit numbered placeholders (`[EMAIL_1]`, `[EMAIL_2]`)
                preserving entity identity instead of collapsing to `[EMAIL]`.
        """
        self.entities = list(entities) if entities is not None else list(_DEFAULT_ENTITIES)
        self._use_presidio = use_presidio
        self._numbered_placeholders = numbered_placeholders
        self._analyzer = None
        self._presidio_checked = False

    def _get_presidio_analyzer(self):
        """Lazily load Presidio `AnalyzerEngine` if enabled and installed."""
        if not self._use_presidio or self._presidio_checked:
            return self._analyzer
        self._presidio_checked = True
        try:
            from presidio_analyzer import AnalyzerEngine

            self._analyzer = AnalyzerEngine()
        except Exception as exc:  # pragma: no cover - optional dependency path
            logger.warning("Presidio unavailable, using deterministic regex redactor: %s", exc)
            self._analyzer = None
        return self._analyzer

    def _detect_regex(self, text: str) -> list[RedactedEntity]:
        """Run deterministic regex entity recognizers across `text`."""
        found: list[RedactedEntity] = []
        for entity_type in self.entities:
            pattern = _REGEX_PATTERNS.get(entity_type)
            if pattern is None:
                continue
            placeholder = _PLACEHOLDERS.get(entity_type, f"[{entity_type}]")
            for match in pattern.finditer(text):
                value = match.group(0)
                if not _is_valid_match(entity_type, value):
                    continue
                found.append(
                    RedactedEntity(
                        entity_type=entity_type,
                        original_value=value,
                        placeholder=placeholder,
                        start=match.start(),
                        end=match.end(),
                    )
                )
        return found

    def redact(
        self,
        text: str,
        *,
        numbered: bool | None = None,
        value_map: dict[tuple[str, str], str] | None = None,
    ) -> PIIRedactionResult:
        """Detect and replace PII spans in `text` with placeholder tokens.

        Args:
            text: Raw user prompt or retrieved workspace document text.
            numbered: Override instance `numbered_placeholders` setting when provided.
            value_map: Optional shared `(entity_type, canonical_value) -> placeholder`
                mapping enabling cross-chunk coreference numbering.

        Returns:
            `PIIRedactionResult` with masked text, audit spans, and timing.
        """
        start_time = perf_counter()
        if not text:
            return PIIRedactionResult(sanitized_text=text, latency_ms=0.0)

        candidates = self._detect_regex(text)
        engine_used = "regex"

        analyzer = self._get_presidio_analyzer()
        if analyzer is not None:  # pragma: no cover - optional dependency path
            presidio_hits = analyzer.analyze(text=text, entities=self.entities, language="en")
            engine_used = "presidio+regex"
            for hit in presidio_hits:
                raw_val = text[hit.start : hit.end]
                if _PROTECTED_ID_PATTERN.fullmatch(raw_val.strip()):
                    continue
                candidates.append(
                    RedactedEntity(
                        entity_type=hit.entity_type,
                        original_value=raw_val,
                        placeholder=_PLACEHOLDERS.get(hit.entity_type, f"[{hit.entity_type}]"),
                        start=hit.start,
                        end=hit.end,
                    )
                )

        selected = _resolve_overlaps(candidates)
        use_numbered = self._numbered_placeholders if numbered is None else numbered
        if use_numbered:
            selected = _assign_numbered_placeholders(
                selected, value_map if value_map is not None else {}
            )

        # Replace spans from right to left so character offsets stay exact
        sanitized = text
        for entity in reversed(selected):
            sanitized = sanitized[: entity.start] + entity.placeholder + sanitized[entity.end :]

        masked_summary = [f"{entity.original_value} -> {entity.placeholder}" for entity in selected]
        elapsed_ms = round((perf_counter() - start_time) * 1000.0, 2)

        return PIIRedactionResult(
            sanitized_text=sanitized,
            pii_detected=bool(selected),
            entities=selected,
            masked_summary=masked_summary,
            engine_used=engine_used,
            latency_ms=elapsed_ms,
        )
