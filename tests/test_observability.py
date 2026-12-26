"""Unit tests for safe offline/online LangSmith + OTEL observability setup."""

from src.config import Settings
from src.observability import configure_observability


def test_observability_noops_safely_without_api_key() -> None:
    """Tracing cleanly stays disabled when `LANGSMITH_API_KEY` is missing."""
    status = configure_observability(Settings(langsmith_tracing=True, langsmith_api_key=""))
    assert status.enabled is False
    assert status.provider == "none"
    assert "not configured" in status.reason


def test_observability_respects_disabled_flag() -> None:
    """Setting `LANGSMITH_TRACING=false` disables tracing even with a key."""
    status = configure_observability(
        Settings(langsmith_tracing=False, langsmith_api_key="lsv2_test_key")
    )
    assert status.enabled is False
    assert status.reason == "LANGSMITH_TRACING=false"
