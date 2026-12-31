"""Unit tests for `PIIRedactor` accuracy, overlap handling, and ID preservation."""

from pathlib import Path

from src.guardrails.pii import PIIRedactor
from src.mcp.schemas import load_gmail_fixtures

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "data" / "mock_fixtures"


def test_redacts_email_phone_ssn_and_api_keys() -> None:
    """Mask emails, international phones, SSNs, and provider API tokens."""
    redactor = PIIRedactor()
    sample = (
        "Email priya.nair@company.internal or call +91-9822011223. "
        "SSN 123-45-6789 and key gsk_ABCDEF1234567890."
    )
    result = redactor.redact(sample)

    assert result.pii_detected is True
    assert "priya.nair@company.internal" not in result.sanitized_text
    assert "+91-9822011223" not in result.sanitized_text
    assert "123-45-6789" not in result.sanitized_text
    assert "gsk_ABCDEF1234567890" not in result.sanitized_text
    assert "[EMAIL]" in result.sanitized_text
    assert "[PHONE]" in result.sanitized_text
    assert "[SSN]" in result.sanitized_text
    assert "[API_KEY]" in result.sanitized_text
    assert len(result.entities) == 4


def test_redacts_valid_luhn_credit_card_only() -> None:
    """Mask Luhn-valid 16-digit cards while ignoring arbitrary 16-digit noise."""
    redactor = PIIRedactor(entities=["CREDIT_CARD"])
    # 4111-1111-1111-1111 is a standard Luhn-valid test card number
    valid = redactor.redact("Card 4111-1111-1111-1111 charged")
    assert valid.pii_detected is True
    assert "[CREDIT_CARD]" in valid.sanitized_text

    invalid = redactor.redact("Serial 4111-1111-1111-1112 ignored")
    assert invalid.pii_detected is False
    assert "4111-1111-1111-1112" in invalid.sanitized_text


def test_preserves_internal_workspace_identifiers() -> None:
    """Never mask Jira, Gmail, or Notion identifiers during PII redaction."""
    redactor = PIIRedactor()
    sample = "Check JIRA-1042, GMAIL-892, and NOTION-08 for the 2026-10-05 patch at 16:00 UTC."
    result = redactor.redact(sample)

    assert result.pii_detected is False
    assert result.sanitized_text == sample


def test_redacts_real_gmail_895_fixture_pii() -> None:
    """Verify real sandbox fixture `GMAIL-895` masks contact email and phone."""
    threads = load_gmail_fixtures(FIXTURES_DIR)
    msg = next(t for t in threads if t.message_id == "GMAIL-895")
    result = PIIRedactor().redact(msg.body)

    assert result.pii_detected is True
    assert "priya.nair@company.internal" not in result.sanitized_text
    assert "+91-9822011223" not in result.sanitized_text
    assert "JIRA-1042" in result.sanitized_text
    assert "JIRA-1048" in result.sanitized_text


def test_respects_entity_scope_and_empty_input() -> None:
    """Mask only configured entity types and handle empty strings safely."""
    redactor = PIIRedactor(entities=["EMAIL_ADDRESS"])
    res = redactor.redact("Reach a@b.com or +91-9822011223")
    assert "[EMAIL]" in res.sanitized_text
    assert "+91-9822011223" in res.sanitized_text

    empty = redactor.redact("")
    assert empty.pii_detected is False
    assert empty.sanitized_text == ""


def test_numbered_placeholders_preserve_coreference_and_distinct_owners() -> None:
    """Numbered mode keeps same identity consistent while separating distinct owners."""
    redactor = PIIRedactor(numbered_placeholders=True)
    sample = (
        "Owner priya.nair@company.internal (+91-9822011223) escalated to "
        "arjun.mehta@company.internal (+91-9811122233); CC Priya.Nair@company.internal."
    )
    res = redactor.redact(sample)
    assert res.sanitized_text == (
        "Owner [EMAIL_1] ([PHONE_1]) escalated to [EMAIL_2] ([PHONE_2]); CC [EMAIL_1]."
    )
    assert [e.placeholder for e in res.entities] == [
        "[EMAIL_1]",
        "[PHONE_1]",
        "[EMAIL_2]",
        "[PHONE_2]",
        "[EMAIL_1]",
    ]
    assert any("-> [EMAIL_1]" in item for item in res.masked_summary)
    assert any("-> [EMAIL_2]" in item for item in res.masked_summary)

    # Shared value_map keeps identities consistent across separate redact() calls
    shared: dict[tuple[str, str], str] = {}
    first = redactor.redact("Assigned to priya.nair@company.internal.", value_map=shared)
    second = redactor.redact(
        "Follow up with arjun.mehta@company.internal and priya.nair@company.internal.",
        value_map=shared,
    )
    assert first.sanitized_text == "Assigned to [EMAIL_1]."
    assert second.sanitized_text == "Follow up with [EMAIL_2] and [EMAIL_1]."
