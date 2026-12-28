"""Checkpointer factory honoring `Settings.checkpointer_type` (`memory`, `sqlite`, `postgres`)."""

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
        ValueError: If `checkpointer_type == "postgres"` and `postgres_uri` is empty.
        RuntimeError: If `checkpointer_type == "postgres"` and
            `langgraph-checkpoint-postgres` is not installed.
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

    postgres_uri = active.postgres_uri.strip()
    if not postgres_uri:
        raise ValueError(
            "CHECKPOINTER_TYPE='postgres' requires a non-empty POSTGRES_URI "
            "(e.g., Neon Serverless Postgres connection string)."
        )
    try:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
    except ImportError as exc:
        raise RuntimeError(
            "Install `langgraph-checkpoint-postgres` and `psycopg[binary]` to enable "
            "CHECKPOINTER_TYPE='postgres'."
        ) from exc

    async with AsyncPostgresSaver.from_conn_string(postgres_uri) as saver:
        await saver.setup()
        yield saver
