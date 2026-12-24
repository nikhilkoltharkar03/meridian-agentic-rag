"""Unit tests for `src.config` settings validation and environment overrides."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import Settings, get_settings


def test_settings_defaults() -> None:
    """Verify sensible defaults load cleanly without requiring a `.env` file."""
    settings = Settings(_env_file=None)
    assert settings.app_port == 8000
    assert settings.primary_llm_model == "llama-3.3-70b-versatile"
    assert settings.groq_fast_model == "llama-3.1-8b-instant"
    assert settings.local_slm_model == "meridian-3b-qlora"
    assert settings.prefer_local_slm is False
    assert settings.semantic_cache_enabled is True
    assert settings.semantic_cache_threshold == 0.96
    assert settings.max_synthesis_tokens == 600
    assert settings.max_context_tokens == 1800
    assert settings.crag_relevance_threshold == 0.70
    assert settings.nli_entailment_threshold == 0.95
    assert settings.mcp_sandbox_mode is True
    assert settings.mcp_fixtures_dir == Path("./data/mock_fixtures")


def test_settings_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify environment variables override default configuration values."""
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("PREFER_LOCAL_SLM", "true")
    monkeypatch.setenv("MCP_SANDBOX_MODE", "false")
    monkeypatch.setenv("MAX_SYNTHESIS_TOKENS", "750")
    monkeypatch.setenv("PRESIDIO_REDACT_ENTITIES", "EMAIL_ADDRESS, PHONE_NUMBER , API_KEY")

    get_settings.cache_clear()
    try:
        settings = Settings(_env_file=None)
        assert settings.app_env == "production"
        assert settings.prefer_local_slm is True
        assert settings.mcp_sandbox_mode is False
        assert settings.max_synthesis_tokens == 750
        assert settings.presidio_entities_list == ["EMAIL_ADDRESS", "PHONE_NUMBER", "API_KEY"]
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    "field_name,bad_value",
    [
        ("semantic_cache_threshold", 1.25),
        ("crag_relevance_threshold", -0.1),
        ("nli_entailment_threshold", 1.01),
        ("prompt_injection_threshold", -0.5),
    ],
)
def test_threshold_validators_reject_out_of_range(field_name: str, bad_value: float) -> None:
    """Reject probability/score thresholds outside `[0.0, 1.0]`."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{field_name: bad_value})


def test_get_settings_returns_cached_singleton() -> None:
    """Ensure `get_settings()` returns the same cached instance across calls."""
    get_settings.cache_clear()
    first = get_settings()
    second = get_settings()
    assert first is second
    get_settings.cache_clear()
