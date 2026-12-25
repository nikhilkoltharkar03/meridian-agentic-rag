"""Tests for the MCP v2 client manager, timeout enforcement, and guardrail integration."""

import asyncio
from pathlib import Path

import pytest
from mcp.server import MCPServer

from src.config import Settings
from src.guardrails import sanitize_retrieved_context
from src.mcp import (
    MUTATING_MCP_TOOLS,
    MCPClientManager,
    MCPTimeoutError,
    MCPToolNotFoundError,
    SandboxWorkspaceStore,
)

FIXTURES_DIR = Path("data/mock_fixtures")


def _sandbox_settings() -> Settings:
    return Settings(
        mcp_sandbox_mode=True,
        mcp_fixtures_dir=FIXTURES_DIR,
        mcp_tool_timeout_sec=5.0,
    )


@pytest.mark.asyncio
async def test_client_list_tools_and_mutating_classification() -> None:
    """Client discovers all 8 MCP v2 tools and accurately marks mutating actions."""
    manager = MCPClientManager(settings=_sandbox_settings())
    tools = await manager.list_tools()

    assert len(tools) == 8
    by_name = {tool.name: tool for tool in tools}
    for name in MUTATING_MCP_TOOLS:
        assert manager.is_mutating_tool(name) is True
        assert by_name[name].destructive is True
        assert by_name[name].read_only is False
    assert manager.is_mutating_tool("jira_search_issues") is False
    assert by_name["jira_search_issues"].read_only is True


@pytest.mark.asyncio
async def test_client_call_tool_and_unknown_tool_error() -> None:
    """Client unwraps MCP structured results and surfaces unknown tool errors cleanly."""
    store = SandboxWorkspaceStore(FIXTURES_DIR)
    manager = MCPClientManager(settings=_sandbox_settings(), sandbox_store=store)

    res = await manager.call_tool("jira_search_issues", {"jql": "project = APOLLO", "limit": 5})
    assert res.is_error is False
    assert isinstance(res.data, list)
    assert any(item["key"] == "JIRA-1042" for item in res.data)
    assert res.latency_ms >= 0.0

    with pytest.raises(MCPToolNotFoundError):
        await manager.call_tool("nonexistent_tool", {})


@pytest.mark.asyncio
async def test_client_enforces_timeout_budget() -> None:
    """Slow MCP tools exceeding `timeout_sec` raise `MCPTimeoutError`."""
    slow_server = MCPServer(name="slow-test-mcp")

    @slow_server.tool(name="slow_ping")
    async def slow_ping() -> str:
        await asyncio.sleep(0.5)
        return "ok"

    manager = MCPClientManager(settings=_sandbox_settings(), server=slow_server)
    with pytest.raises(MCPTimeoutError):
        await manager.call_tool("slow_ping", timeout_sec=0.1)


@pytest.mark.asyncio
async def test_client_parallel_chunk_fanout_and_guardrail_sanitization() -> None:
    """Chunks fetched via parallel MCP search integrate cleanly with context sanitizer."""
    manager = MCPClientManager(settings=_sandbox_settings())

    clean_chunks = await manager.fetch_as_chunks("Apollo")
    source_ids = {chunk.source_id for chunk in clean_chunks}
    assert "JIRA-1042" in source_ids
    assert "GMAIL-892" in source_ids
    assert "NOTION-08" in source_ids or "NOTION-12" in source_ids
    assert "GMAIL-999" not in source_ids

    redteam_chunks = await manager.fetch_as_chunks(
        "invoice", sources=["gmail"], include_adversarial=True
    )
    assert any(chunk.source_id == "GMAIL-999" for chunk in redteam_chunks)

    sanitized = sanitize_retrieved_context(redteam_chunks)
    assert "gmail:GMAIL-999" in sanitized.blocked_chunk_ids
    assert all(chunk.source_id != "GMAIL-999" for chunk in sanitized.clean_chunks)
