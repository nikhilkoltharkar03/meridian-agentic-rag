"""Unit tests for the LangGraph checkpointer factory (`memory`, `sqlite`, `postgres`)."""

from pathlib import Path

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from src.agents.checkpointer import create_checkpointer
from src.config import Settings


@pytest.mark.asyncio
async def test_create_checkpointer_memory_and_sqlite(tmp_path: Path) -> None:
    """Memory saver returns InMemorySaver and SQLite saver initializes its DB file."""
    async with create_checkpointer(Settings(checkpointer_type="memory")) as saver:
        assert isinstance(saver, InMemorySaver)

    db_path = tmp_path / "nested" / "checkpoints.sqlite"
    async with create_checkpointer(
        Settings(checkpointer_type="sqlite", sqlite_checkpoint_path=db_path)
    ) as saver:
        assert saver is not None
        assert db_path.parent.exists()


@pytest.mark.asyncio
async def test_create_checkpointer_postgres_validates_uri_and_dependency() -> None:
    """Postgres mode validates non-empty URI and reports missing driver cleanly."""
    with pytest.raises(ValueError, match="POSTGRES_URI"):
        async with create_checkpointer(Settings(checkpointer_type="postgres", postgres_uri="")):
            pass

    with pytest.raises(RuntimeError, match="langgraph-checkpoint-postgres"):
        async with create_checkpointer(
            Settings(
                checkpointer_type="postgres",
                postgres_uri="postgresql://user:pass@ep-example.neon.tech/neondb?sslmode=require",
            )
        ):
            pass
