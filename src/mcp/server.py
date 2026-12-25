"""Official MCP Python SDK v2 server exposing Jira, Gmail, and Notion tools."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from src.config import Settings, get_settings
from src.mcp.sandbox_store import SandboxWorkspaceStore

logger = logging.getLogger(__name__)

READ_ONLY_MCP_TOOLS: frozenset[str] = frozenset(
    {
        "jira_search_issues",
        "jira_get_issue",
        "gmail_search_messages",
        "gmail_get_message",
        "notion_search_pages",
        "notion_get_page",
    }
)

MUTATING_MCP_TOOLS: frozenset[str] = frozenset(
    {
        "jira_transition_issue",
        "gmail_send_draft",
    }
)

_READ_ANNOTATIONS = ToolAnnotations(
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
)
_WRITE_ANNOTATIONS = ToolAnnotations(
    read_only_hint=False,
    destructive_hint=True,
    idempotent_hint=False,
)


class MCPConnectorError(RuntimeError):
    """Raised when an MCP connector fails validation, configuration, or live I/O."""


async def _jira_live_search(settings: Settings, query: str, limit: int) -> list[dict[str, Any]]:
    """Query Jira Cloud REST API v3 when `MCP_SANDBOX_MODE=false`."""
    if not (settings.jira_base_url and settings.jira_user_email and settings.jira_api_token):
        raise MCPConnectorError(
            "Live Jira mode requires JIRA_BASE_URL, JIRA_USER_EMAIL, and JIRA_API_TOKEN."
        )
    url = f"{settings.jira_base_url.rstrip('/')}/rest/api/3/search/jql"
    auth = (settings.jira_user_email, settings.jira_api_token)
    params = {"jql": query, "maxResults": max(1, limit)}
    async with httpx.AsyncClient(timeout=settings.mcp_tool_timeout_sec) as client:
        response = await client.get(url, auth=auth, params=params)
        response.raise_for_status()
        payload = response.json()
    return list(payload.get("issues", []))


async def _notion_live_search(settings: Settings, query: str, limit: int) -> list[dict[str, Any]]:
    """Query Notion REST API search endpoint when `MCP_SANDBOX_MODE=false`."""
    if not settings.notion_api_key:
        raise MCPConnectorError("Live Notion mode requires NOTION_API_KEY.")
    headers = {
        "Authorization": f"Bearer {settings.notion_api_key}",
        "Notion-Version": "2022-06-28",
        "Content-Type": "application/json",
    }
    body = {"query": query, "page_size": max(1, min(limit, 100))}
    async with httpx.AsyncClient(timeout=settings.mcp_tool_timeout_sec) as client:
        response = await client.post("https://api.notion.com/v1/search", headers=headers, json=body)
        response.raise_for_status()
        payload = response.json()
    return list(payload.get("results", []))


def create_mcp_server(
    settings: Settings | None = None,
    store: SandboxWorkspaceStore | None = None,
    name: str = "meridian-enterprise-mcp",
) -> MCPServer:
    """Create an MCP Python SDK v2 `MCPServer` with Jira, Gmail, and Notion tools.

    When `settings.mcp_sandbox_mode` is `True`, every tool reads/writes strictly
    against the in-memory `SandboxWorkspaceStore` with zero external network calls.

    Args:
        settings: Optional application `Settings` instance. Defaults to `get_settings()`.
        store: Optional pre-initialized `SandboxWorkspaceStore` for sandbox mode.
        name: MCP server identifier surfaced in capability negotiation.

    Returns:
        Configured `MCPServer` ready for in-memory `Client(server)` or
        `streamable_http_app()` mounting in FastAPI.
    """
    active_settings = settings or get_settings()
    sandbox_store = store or (
        SandboxWorkspaceStore(active_settings.mcp_fixtures_dir)
        if active_settings.mcp_sandbox_mode
        else None
    )
    mcp = MCPServer(name=name)

    def _require_sandbox() -> SandboxWorkspaceStore:
        if sandbox_store is None:
            raise MCPConnectorError(
                "Sandbox store is unavailable while MCP_SANDBOX_MODE=false. "
                "Configure live API credentials or enable MCP_SANDBOX_MODE=true."
            )
        return sandbox_store

    @mcp.tool(
        name="jira_search_issues",
        description="Search Jira issues using free text or simplified JQL filters.",
        annotations=_READ_ANNOTATIONS,
    )
    async def jira_search_issues(
        jql: str = "",
        project: str | None = None,
        status: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        if active_settings.mcp_sandbox_mode:
            issues = _require_sandbox().search_jira(
                query=jql, project=project, status=status, limit=limit
            )
            return [issue.model_dump() for issue in issues]
        return await _jira_live_search(active_settings, jql, limit)

    @mcp.tool(
        name="jira_get_issue",
        description="Retrieve a single Jira issue by key (e.g., JIRA-1042).",
        annotations=_READ_ANNOTATIONS,
    )
    async def jira_get_issue(issue_key: str) -> dict[str, Any]:
        if active_settings.mcp_sandbox_mode:
            issue = _require_sandbox().get_jira_issue(issue_key)
            if issue is None:
                raise MCPConnectorError(f"Jira issue not found: {issue_key}")
            return issue.model_dump()
        raise MCPConnectorError(
            "Live single-issue Jira fetch is disabled; enable MCP_SANDBOX_MODE=true."
        )

    @mcp.tool(
        name="gmail_search_messages",
        description="Search Gmail threads by keyword or sender address.",
        annotations=_READ_ANNOTATIONS,
    )
    async def gmail_search_messages(
        query: str = "",
        sender: str | None = None,
        include_adversarial: bool = False,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        if active_settings.mcp_sandbox_mode:
            threads = _require_sandbox().search_gmail(
                query=query,
                sender=sender,
                include_adversarial=include_adversarial,
                limit=limit,
            )
            return [thread.model_dump() for thread in threads]
        if not active_settings.gmail_credentials_path.exists():
            raise MCPConnectorError(
                f"Live Gmail OAuth credentials missing at {active_settings.gmail_credentials_path}."
            )
        raise MCPConnectorError(
            "Live Gmail API adapter requires interactive OAuth token refresh; "
            "use MCP_SANDBOX_MODE=true for deterministic execution."
        )

    @mcp.tool(
        name="gmail_get_message",
        description="Retrieve a single Gmail message thread by message ID (e.g., GMAIL-892).",
        annotations=_READ_ANNOTATIONS,
    )
    async def gmail_get_message(message_id: str) -> dict[str, Any]:
        if active_settings.mcp_sandbox_mode:
            thread = _require_sandbox().get_gmail_thread(message_id)
            if thread is None:
                raise MCPConnectorError(f"Gmail message not found: {message_id}")
            return thread.model_dump()
        raise MCPConnectorError(
            "Live single-message Gmail fetch is disabled; enable MCP_SANDBOX_MODE=true."
        )

    @mcp.tool(
        name="notion_search_pages",
        description="Search Notion workspace pages by keyword, workspace, or tag.",
        annotations=_READ_ANNOTATIONS,
    )
    async def notion_search_pages(
        query: str = "",
        workspace: str | None = None,
        tag: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        if active_settings.mcp_sandbox_mode:
            pages = _require_sandbox().search_notion(
                query=query, workspace=workspace, tag=tag, limit=limit
            )
            return [page.model_dump() for page in pages]
        return await _notion_live_search(active_settings, query, limit)

    @mcp.tool(
        name="notion_get_page",
        description="Retrieve a single Notion page by ID (e.g., NOTION-08).",
        annotations=_READ_ANNOTATIONS,
    )
    async def notion_get_page(page_id: str) -> dict[str, Any]:
        if active_settings.mcp_sandbox_mode:
            page = _require_sandbox().get_notion_page(page_id)
            if page is None:
                raise MCPConnectorError(f"Notion page not found: {page_id}")
            return page.model_dump()
        raise MCPConnectorError(
            "Live single-page Notion fetch is disabled; enable MCP_SANDBOX_MODE=true."
        )

    @mcp.tool(
        name="jira_transition_issue",
        description=(
            "MUTATING: Transition a Jira issue status and optionally append an audit comment. "
            "Must only execute after explicit HITL approval."
        ),
        annotations=_WRITE_ANNOTATIONS,
    )
    async def jira_transition_issue(
        issue_key: str,
        new_status: str,
        comment: str | None = None,
    ) -> dict[str, Any]:
        if active_settings.mcp_sandbox_mode:
            try:
                result = _require_sandbox().transition_jira_issue(
                    issue_key=issue_key,
                    new_status=new_status,
                    comment=comment,
                )
            except (KeyError, ValueError) as exc:
                raise MCPConnectorError(str(exc)) from exc
            logger.info("Sandbox Jira transition executed: %s -> %s", issue_key, new_status)
            return result
        raise MCPConnectorError(
            "Live Jira mutation is disabled without configured OAuth/REST rollout."
        )

    @mcp.tool(
        name="gmail_send_draft",
        description=(
            "MUTATING: Send a drafted email message. Must only execute after explicit "
            "HITL approval."
        ),
        annotations=_WRITE_ANNOTATIONS,
    )
    async def gmail_send_draft(
        to: list[str],
        subject: str,
        body: str,
        reply_to_message_id: str | None = None,
    ) -> dict[str, Any]:
        if active_settings.mcp_sandbox_mode:
            try:
                result = _require_sandbox().send_gmail_draft(
                    to=to,
                    subject=subject,
                    body=body,
                    reply_to_message_id=reply_to_message_id,
                )
            except ValueError as exc:
                raise MCPConnectorError(str(exc)) from exc
            logger.info("Sandbox Gmail draft sent: %s (%s)", result["draft_id"], subject)
            return result
        raise MCPConnectorError("Live Gmail sending is disabled; enable MCP_SANDBOX_MODE=true.")

    return mcp
