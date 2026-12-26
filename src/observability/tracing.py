"""Safe LangSmith + OpenTelemetry tracing configuration."""

from __future__ import annotations

import logging
import os

from pydantic import BaseModel

from src.config import Settings, get_settings

logger = logging.getLogger(__name__)


class TracingStatus(BaseModel):
    """Status snapshot returned after initializing observability."""

    enabled: bool = False
    provider: str = "none"
    project: str = ""
    otel_configured: bool = False
    reason: str = ""


def configure_observability(settings: Settings | None = None) -> TracingStatus:
    """Configure LangSmith and OpenTelemetry tracing when credentials are present.

    Runs as a safe no-op in offline sandbox mode or CI environments without
    `LANGSMITH_API_KEY`, so local tests and demos never stall on telemetry egress.

    Args:
        settings: Optional application `Settings`. Defaults to `get_settings()`.

    Returns:
        `TracingStatus` describing whether tracing was activated.
    """
    active = settings or get_settings()
    if not active.langsmith_tracing:
        return TracingStatus(
            enabled=False,
            provider="none",
            project=active.langsmith_project,
            reason="LANGSMITH_TRACING=false",
        )

    if not active.langsmith_api_key:
        return TracingStatus(
            enabled=False,
            provider="none",
            project=active.langsmith_project,
            reason="LANGSMITH_API_KEY not configured (offline no-op mode).",
        )

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_ENDPOINT"] = active.langsmith_endpoint
    os.environ["LANGSMITH_API_KEY"] = active.langsmith_api_key
    os.environ["LANGSMITH_PROJECT"] = active.langsmith_project

    otel_ok = False
    if active.langsmith_otel_enabled:
        os.environ["LANGSMITH_OTEL_ENABLED"] = "true"
        try:
            from langsmith.integrations.otel import configure

            configure(project_name=active.langsmith_project)
            otel_ok = True
        except Exception as exc:
            logger.warning("LangSmith OTEL configuration skipped: %s", exc)

    return TracingStatus(
        enabled=True,
        provider="langsmith",
        project=active.langsmith_project,
        otel_configured=otel_ok,
        reason="LangSmith tracing activated.",
    )
