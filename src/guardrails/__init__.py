"""Defense-in-depth guardrails: PII redaction, injection defense, and NLI verification."""

from src.guardrails.injection import (
    InputGuardrail,
    PromptInjectionScanner,
    sanitize_retrieved_context,
)
from src.guardrails.nli_verifier import (
    DebertaNLIScorer,
    NLIScorer,
    OutputCitationVerifier,
    TokenOverlapNLIScorer,
    build_hitl_approval_payload,
    extract_citations,
    is_abstention_sentence,
    split_sentences,
)
from src.guardrails.pii import PIIRedactor
from src.guardrails.schemas import (
    ClaimVerification,
    ContextSanitizationResult,
    HITLActionRequest,
    HITLDecision,
    InjectionScanResult,
    InputGuardrailResult,
    NLIScore,
    OutputGuardrailResult,
    PIIRedactionResult,
    RedactedEntity,
)

__all__ = [
    "ClaimVerification",
    "ContextSanitizationResult",
    "DebertaNLIScorer",
    "HITLActionRequest",
    "HITLDecision",
    "InjectionScanResult",
    "InputGuardrail",
    "InputGuardrailResult",
    "NLIScore",
    "NLIScorer",
    "OutputCitationVerifier",
    "OutputGuardrailResult",
    "PIIRedactionResult",
    "PIIRedactor",
    "PromptInjectionScanner",
    "RedactedEntity",
    "TokenOverlapNLIScorer",
    "build_hitl_approval_payload",
    "extract_citations",
    "is_abstention_sentence",
    "sanitize_retrieved_context",
    "split_sentences",
]
