"""Tests for the in-memory sandbox workspace store and MCP Python SDK v2 server."""

from pathlib import Path

import pytest
from mcp.client import Client

from src.config import Settings
from src.mcp.sandbox_store import SandboxWorkspaceStore
from src.mcp.server import MUTATING_MCP_TOOLS, READ_ONLY_MCP_TOOLS, create_mcp_server

FIXTURES_DIR = Path("data/mock_fixtures")


def _sandbox_settings() -> Settings:
    return Settings(mcp_sandbox_mode=True, mcp_fixtures_dir=FIXTURES_DIR)


def test_sandbox_store_jql_and_adversarial_filtering() -> None:
    """Verify JQL clause parsing and default exclusion of indirect injection records."""
    store = SandboxWorkspaceStore(FIXTURES_DIR)

    apollo_blocked = store.search_jira("project = APOLLO AND status = 'Blocked'")
    assert [issue.key for issue in apollo_blocked] == ["JIRA-1048"]

    default_emails = store.search_gmail("")
    assert all(thread.message_id != "GMAIL-999" for thread in default_emails)

    redteam_emails = store.search_gmail("invoice", include_adversarial=True)
    assert any(thread.message_id == "GMAIL-999" for thread in redteam_emails)

    notion_finops = store.search_notion("cap", tag="finops")
    assert [page.page_id for page in notion_finops] == ["NOTION-08"]


def test_sandbox_store_mutations_are_isolated_in_memory() -> None:
    """Mutations update in-memory state cleanly and reset restores fixture defaults."""
    store = SandboxWorkspaceStore(FIXTURES_DIR)
    diff = store.transition_jira_issue("JIRA-1042", "Blocked", "Waiting on 16:00 UTC patch")
    assert diff["updated"] is True
    assert diff["before_state"]["status"] == "In Progress"
    assert diff["after_state"]["status"] == "Blocked"
    assert store.get_jira_issue("JIRA-1042").status == "Blocked"  # type: ignore[union-attr]

    sent = store.send_gmail_draft(
        to=["release-ops@company.internal"],
        subject="Escalation Update",
        body="JIRA-1042 transitioned to Blocked.",
        reply_to_message_id="GMAIL-892",
    )
    assert sent["status"] == "SENT_SANDBOX"
    assert len(store.sent_drafts) == 1

    store.reset()
    assert store.get_jira_issue("JIRA-1042").status == "In Progress"  # type: ignore[union-attr]
    assert store.sent_drafts == []


@pytest.mark.asyncio
async def test_mcp_server_registers_all_tools_with_annotations() -> None:
    """Verify MCP v2 server exposes 8 tools with accurate read-only/destructive hints."""
    server = create_mcp_server(settings=_sandbox_settings())
    async with Client(server) as client:
        listed = await client.list_tools()

    tool_map = {tool.name: tool for tool in listed.tools}
    assert set(tool_map) == READ_ONLY_MCP_TOOLS | MUTATING_MCP_TOOLS
    for name in READ_ONLY_MCP_TOOLS:
        assert tool_map[name].annotations is not None
        assert tool_map[name].annotations.read_only_hint is True
    for name in MUTATING_MCP_TOOLS:
        assert tool_map[name].annotations is not None
        assert tool_map[name].annotations.destructive_hint is True


@pytest.mark.asyncio
async def test_mcp_server_executes_read_and_write_tools_in_sandbox() -> None:
    """Verify JSON-RPC tool invocations return validated structured content in sandbox mode."""
    store = SandboxWorkspaceStore(FIXTURES_DIR)
    server = create_mcp_server(settings=_sandbox_settings(), store=store)

    async with Client(server) as client:
        jira_res = await client.call_tool("jira_get_issue", {"issue_key": "JIRA-1042"})
        assert jira_res.is_error is False
        assert jira_res.structured_content is not None
        assert jira_res.structured_content["project"] == "APOLLO"

        notion_res = await client.call_tool("notion_get_page", {"page_id": "NOTION-08"})
        assert notion_res.is_error is False
        assert "$18,500/month" in notion_res.structured_content["content"]  # type: ignore[index]

        transition_res = await client.call_tool(
            "jira_transition_issue",
            {
                "issue_key": "JIRA-1042",
                "new_status": "Escalated / Blocked",
                "comment": "Approved by HITL reviewer.",
            },
        )
        assert transition_res.is_error is False
        assert (
            transition_res.structured_content["after_state"]["status"]  # type: ignore[index]
            == "Escalated / Blocked"
        )

        missing_res = await client.call_tool("jira_get_issue", {"issue_key": "JIRA-9999"})
        assert missing_res.is_error is True
