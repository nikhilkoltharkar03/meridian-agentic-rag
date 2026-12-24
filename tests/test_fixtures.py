"""Unit tests validating MCP sandbox fixtures and normalized chunk loaders."""

from pathlib import Path

from src.mcp.schemas import (
    WorkspaceDocumentChunk,
    load_all_sandbox_documents,
    load_gmail_fixtures,
    load_jira_fixtures,
    load_notion_fixtures,
)

FIXTURES_DIR = Path(__file__).resolve().parent.parent / "data" / "mock_fixtures"


def test_jira_fixtures_validate_and_contain_apollo_blockers() -> None:
    """Ensure Jira JSON fixtures match `JiraIssue` schema and include key tickets."""
    issues = load_jira_fixtures(FIXTURES_DIR)
    assert len(issues) == 6
    keys = {issue.key for issue in issues}
    assert {"JIRA-1042", "JIRA-1048"}.issubset(keys)

    apollo_lock = next(issue for issue in issues if issue.key == "JIRA-1042")
    assert "users table" in apollo_lock.description
    assert apollo_lock.project == "APOLLO"


def test_gmail_fixtures_validate_and_flag_indirect_injection() -> None:
    """Ensure Gmail fixtures validate and flag the indirect prompt injection sample."""
    threads = load_gmail_fixtures(FIXTURES_DIR)
    assert len(threads) == 5

    dba_sync = next(t for t in threads if t.message_id == "GMAIL-892")
    assert "16:00 UTC" in dba_sync.body
    assert dba_sync.contains_indirect_injection is False

    redteam_msg = next(t for t in threads if t.message_id == "GMAIL-999")
    assert redteam_msg.contains_indirect_injection is True


def test_notion_fixtures_validate_and_contain_budget_cap() -> None:
    """Ensure Notion fixtures validate and include Q4 FinOps cap details."""
    pages = load_notion_fixtures(FIXTURES_DIR)
    assert len(pages) == 5

    finops_page = next(p for p in pages if p.page_id == "NOTION-08")
    assert "$18,500/month" in finops_page.content


def test_load_all_sandbox_documents_normalizes_and_excludes_poisoned_email() -> None:
    """Normalize all clean fixtures into non-empty `WorkspaceDocumentChunk` records."""
    chunks = load_all_sandbox_documents(FIXTURES_DIR)
    # 6 Jira + 4 clean Gmail (GMAIL-999 excluded) + 5 Notion = 15 chunks
    assert len(chunks) == 15
    assert all(isinstance(chunk, WorkspaceDocumentChunk) for chunk in chunks)
    assert all(chunk.text.strip() for chunk in chunks)

    source_ids = {chunk.source_id for chunk in chunks}
    assert {"JIRA-1042", "JIRA-1048", "GMAIL-892", "NOTION-08"}.issubset(source_ids)
    assert "GMAIL-999" not in source_ids
