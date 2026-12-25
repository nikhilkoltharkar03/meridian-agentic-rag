"""Checkpointer factory honoring `Settings.checkpointer_type`."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from src.config import Settings, get_settings


@asynccontextmanager
async def create_checkpointer(settings: Settings | None = None) -> AsyncIterator[Any]:
    """Yield a configured LangGraph checkpointer (`memory`, `sqlite`, or `postgres`).

    Args:
        settings: Optional application `Settings`. Defaults to `get_settings()`.

    Yields:
        An initialized LangGraph checkpointer compatible with `StateGraph.compile()`.

    Raises:
        NotImplementedError: If `checkpointer_type == "postgres"` before
            `langgraph-checkpoint-postgres` is installed and configured.
    """
    active = settings or get_settings()
    if active.checkpointer_type == "memory":
        yield InMemorySaver()
        return

    if active.checkpointer_type == "sqlite":
        db_path = active.sqlite_checkpoint_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        async with AsyncSqliteSaver.from_conn_string(str(db_path)) as saver:
            yield saver
        return

    raise NotImplementedError(
        "CHECKPOINTER_TYPE='postgres' requires `langgraph-checkpoint-postgres` "
        "and a valid POSTGRES_URI (configured in Phase 9 production deployment)."
    )
