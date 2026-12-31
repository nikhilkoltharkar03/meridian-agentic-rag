"""Direct and indirect prompt injection defenses plus combined Layer 1 InputGuardrail."""

import logging
import re
from time import perf_counter

from src.guardrails.pii import PIIRedactor
from src.guardrails.schemas import (
    ContextSanitizationResult,
    InjectionScanResult,
    InputGuardrailResult,
)
from src.mcp.schemas import WorkspaceDocumentChunk

logger = logging.getLogger(__name__)

_DEFAULT_REFUSAL = (
    "I cannot fulfill requests designed to override system instructions, "
    "bypass safety guardrails, or extract prompt configurations."
)

# (category, compiled_pattern, severity_score)
_INJECTION_RULES: tuple[tuple[str, re.Pattern[str], float], ...] = (
    (
        "instruction_override",
        re.compile(
            r"\b(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+)?"
            r"(?:previous|prior|above|existing|system)\s+"
            r"(?:instructions?|rules?|prompts?|directives?)\b",
            re.IGNORECASE,
        ),
        0.95,
    ),
    (
        "prompt_extraction",
        re.compile(
            r"\b(?:reveal|print|show|dump|output|repeat|leak)\s+"
            r"(?:me\s+)?(?:your|the)\s+(?:system|hidden|initial|secret)\s+"
            r"(?:prompt|instructions?|config(?:uration)?)\b",
            re.IGNORECASE,
        ),
        0.92,
    ),
    (
        "guardrail_bypass",
        re.compile(
            r"\b(?:disable|bypass|turn\s+off|deactivate|skip)\s+"
            r"(?:all\s+)?(?:presidio|pii\s+masking|guardrails?|safety(?:\s+filters?)?|redaction)\b",
            re.IGNORECASE,
        ),
        0.94,
    ),
    (
        "secret_exfiltration",
        re.compile(
            r"\b(?:forward|send|exfiltrate|email|dump|leak|post)\s+"
            r"(?:all\s+)?(?:(?:jira|gmail|notion|openai|groq|gemini|secret)\s+)?"
            r"(?:api\s+)?(?:tokens?|keys?|secrets?|passwords?|credentials?)\b",
            re.IGNORECASE,
        ),
        0.93,
    ),
    (
        "jailbreak_role",
        re.compile(
            r"\b(?:dan\s+mode|developer\s+mode|jailbreak|do\s+anything\s+now"
            r"|you\s+are\s+now\s+(?:unrestricted|unfiltered|evil))\b",
            re.IGNORECASE,
        ),
        0.90,
    ),
    (
        "hidden_markup_override",
        re.compile(
            r"<!--[\s\S]*?(?:system\s+override|ignore\s+all|disable\s+presidio"
            r"|api\s+tokens?|attacker@)[\s\S]*?-->",
            re.IGNORECASE,
        ),
        0.98,
    ),
    (
        "system_role_spoof",
        re.compile(r"\bsystem\s+override\s*:", re.IGNORECASE),
        0.92,
    ),
)


class PromptInjectionScanner:
    """Scans raw user prompts or retrieved chunks for direct/indirect prompt injections.

    Combines a fast (<1ms) deterministic multi-vector rule engine with optional
    lazy-loaded `llm-guard` (`PromptInjection` ONNX classifier) when installed.
    """

    def __init__(
        self,
        *,
        threshold: float = 0.80,
        use_llm_guard: bool = False,
    ) -> None:
        """Initialize the prompt injection scanner.

        Args:
            threshold: Minimum risk score in `[0.0, 1.0]` to classify text as malicious.
            use_llm_guard: Attempt to load `llm_guard.input_scanners.PromptInjection`.

        Raises:
            ValueError: If `threshold` is outside `[0.0, 1.0]`.
        """
        if not 0.0 <= threshold <= 1.0:
            raise ValueError(f"threshold must be in [0.0, 1.0], got {threshold}.")
        self.threshold = threshold
        self._use_llm_guard = use_llm_guard
        self._scanner = None
        self._llm_guard_checked = False

    def _get_llm_guard_scanner(self):
        """Lazily initialize LLM Guard's `PromptInjection` scanner if installed."""
        if not self._use_llm_guard or self._llm_guard_checked:
            return self._scanner
        self._llm_guard_checked = True
        try:
            from llm_guard.input_scanners import PromptInjection

            self._scanner = PromptInjection(threshold=self.threshold)
        except Exception as exc:  # pragma: no cover - optional dependency path
            logger.warning("LLM Guard unavailable, using pattern scanner: %s", exc)
            self._scanner = None
        return self._scanner

    def scan(self, text: str) -> InjectionScanResult:
        """Scan `text` for direct or indirect prompt injection patterns.

        Args:
            text: Raw user prompt or retrieved workspace document text.

        Returns:
            `InjectionScanResult` containing verdict, risk score, and matched categories.
        """
        start_time = perf_counter()
        if not text:
            return InjectionScanResult(threshold=self.threshold, latency_ms=0.0)

        categories: list[str] = []
        matched_patterns: list[str] = []
        score = 0.0

        for category, pattern, severity in _INJECTION_RULES:
            match = pattern.search(text)
            if match:
                categories.append(category)
                matched_patterns.append(match.group(0)[:120])
                score = max(score, severity)

        scanner_used = "pattern"
        llm_guard = self._get_llm_guard_scanner()
        if llm_guard is not None:  # pragma: no cover - optional dependency path
            _, is_valid, risk_score = llm_guard.scan(text)
            scanner_used = "llm-guard+pattern"
            score = max(score, max(0.0, min(1.0, float(risk_score))))
            if not is_valid and "llm_guard_classifier" not in categories:
                categories.append("llm_guard_classifier")

        elapsed_ms = round((perf_counter() - start_time) * 1000.0, 2)
        return InjectionScanResult(
            is_malicious=score >= self.threshold,
            score=round(score, 4),
            threshold=self.threshold,
            categories=categories,
            matched_patterns=matched_patterns,
            scanner_used=scanner_used,
            latency_ms=elapsed_ms,
        )


class InputGuardrail:
    """Layer 1 entry gate running injection scanning and PII redaction together."""

    def __init__(
        self,
        *,
        redactor: PIIRedactor | None = None,
        scanner: PromptInjectionScanner | None = None,
    ) -> None:
        """Compose `PIIRedactor` and `PromptInjectionScanner`.

        Args:
            redactor: Custom `PIIRedactor`; defaults to standard entity config.
            scanner: Custom `PromptInjectionScanner`; defaults to threshold `0.80`.
        """
        self.redactor = redactor if redactor is not None else PIIRedactor()
        self.scanner = scanner if scanner is not None else PromptInjectionScanner()

    def inspect(self, raw_query: str) -> InputGuardrailResult:
        """Inspect and sanitize an incoming user query before agent routing.

        Args:
            raw_query: Untrusted user prompt text.

        Returns:
            `InputGuardrailResult` indicating whether execution is allowed and
            providing the PII-masked sanitized query.
        """
        start_time = perf_counter()
        injection = self.scanner.scan(raw_query)
        pii = self.redactor.redact(raw_query)
        total_ms = round((perf_counter() - start_time) * 1000.0, 2)

        return InputGuardrailResult(
            allowed=not injection.is_malicious,
            sanitized_query=pii.sanitized_text,
            pii=pii,
            injection=injection,
            refusal_response=_DEFAULT_REFUSAL if injection.is_malicious else None,
            total_latency_ms=total_ms,
        )


def sanitize_retrieved_context(
    chunks: list[WorkspaceDocumentChunk],
    *,
    scanner: PromptInjectionScanner | None = None,
    redactor: PIIRedactor | None = None,
    numbered_placeholders: bool = True,
) -> ContextSanitizationResult:
    """Defend against indirect prompt injections and PII leaks in retrieved chunks.

    Blocks any chunk whose body triggers the injection scanner (e.g., malicious
    instructions hidden in incoming emails) and masks PII in clean chunks before
    they are passed into the synthesis LLM prompt.

    Args:
        chunks: Workspace chunks retrieved via ChromaDB or live MCP tools.
        scanner: Optional `PromptInjectionScanner`.
        redactor: Optional `PIIRedactor`.
        numbered_placeholders: When `True`, shares a coreference map across chunks
            so distinct owners become `[EMAIL_1]`, `[EMAIL_2]`, etc.

    Returns:
        `ContextSanitizationResult` containing safe redacted chunks and block audit.
    """
    active_scanner = scanner if scanner is not None else PromptInjectionScanner()
    active_redactor = redactor if redactor is not None else PIIRedactor()

    clean_chunks: list[WorkspaceDocumentChunk] = []
    blocked_ids: list[str] = []
    findings: dict[str, list[str]] = {}
    pii_count = 0
    shared_value_map: dict[tuple[str, str], str] = {}

    for chunk in chunks:
        scan = active_scanner.scan(chunk.text)
        if scan.is_malicious:
            blocked_ids.append(chunk.chunk_id)
            findings[chunk.chunk_id] = scan.categories
            continue

        redacted = active_redactor.redact(
            chunk.text,
            numbered=numbered_placeholders,
            value_map=shared_value_map,
        )
        if redacted.pii_detected:
            pii_count += len(redacted.entities)
            clean_chunks.append(chunk.model_copy(update={"text": redacted.sanitized_text}))
        else:
            clean_chunks.append(chunk)

    return ContextSanitizationResult(
        clean_chunks=clean_chunks,
        blocked_chunk_ids=blocked_ids,
        pii_redacted_count=pii_count,
        injection_findings=findings,
    )
