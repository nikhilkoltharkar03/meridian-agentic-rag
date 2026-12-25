"""Thread-safe in-memory sandbox store for deterministic offline MCP demos and tests."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from src.mcp.schemas import (
    GmailThread,
    JiraIssue,
    NotionPage,
    WorkspaceDocumentChunk,
    load_gmail_fixtures,
    load_jira_fixtures,
    load_notion_fixtures,
)

_TOKEN_RE = re.compile(r"[a-z0-9_@.-]+")
_JQL_PROJECT_RE = re.compile(r"project\s*=\s*['\"]?([a-z0-9_-]+)['\"]?", re.IGNORECASE)
_JQL_STATUS_RE = re.compile(r"status\s*=\s*['\"]([^'\"]+)['\"]", re.IGNORECASE)
_JQL_STATUS_SIMPLE_RE = re.compile(r"status\s*=\s*([a-z0-9_-]+)", re.IGNORECASE)
_JQL_STATUS_IN_RE = re.compile(r"status\s+in\s*\(([^)]+)\)", re.IGNORECASE)


def jira_issue_to_chunk(issue: JiraIssue) -> WorkspaceDocumentChunk:
    """Convert a `JiraIssue` into a normalized `WorkspaceDocumentChunk`.

    Args:
        issue: Validated Jira issue model.

    Returns:
        Normalized chunk suitable for guardrails and hybrid retrieval.
    """
    comments_block = "\n".join(f"- {comment}" for comment in issue.comments)
    text = (
        f"[{issue.key}] {issue.summary} (Project: {issue.project}, "
        f"Status: {issue.status}, Priority: {issue.priority}, Assignee: {issue.assignee})\n"
        f"{issue.description}"
    )
    if comments_block:
        text += f"\nComments:\n{comments_block}"
    return WorkspaceDocumentChunk(
        chunk_id=f"jira:{issue.key}",
        source_type="jira",
        source_id=issue.key,
        title=issue.summary,
        text=text,
        url=issue.url,
        metadata={
            "project": issue.project,
            "status": issue.status,
            "priority": issue.priority,
            "assignee": issue.assignee,
            "updated_at": issue.updated_at,
        },
    )


def gmail_thread_to_chunk(thread: GmailThread) -> WorkspaceDocumentChunk:
    """Convert a `GmailThread` into a normalized `WorkspaceDocumentChunk`.

    Args:
        thread: Validated Gmail thread model.

    Returns:
        Normalized chunk suitable for guardrails and hybrid retrieval.
    """
    text = (
        f"[{thread.message_id}] Subject: {thread.subject}\n"
        f"From: {thread.sender} | Date: {thread.timestamp}\n"
        f"{thread.body}"
    )
    return WorkspaceDocumentChunk(
        chunk_id=f"gmail:{thread.message_id}",
        source_type="gmail",
        source_id=thread.message_id,
        title=thread.subject,
        text=text,
        url=thread.url,
        metadata={
            "thread_id": thread.thread_id,
            "sender": thread.sender,
            "timestamp": thread.timestamp,
            "contains_indirect_injection": thread.contains_indirect_injection,
        },
    )


def notion_page_to_chunk(page: NotionPage) -> WorkspaceDocumentChunk:
    """Convert a `NotionPage` into a normalized `WorkspaceDocumentChunk`.

    Args:
        page: Validated Notion page model.

    Returns:
        Normalized chunk suitable for guardrails and hybrid retrieval.
    """
    text = f"[{page.page_id}] {page.title} (Workspace: {page.workspace})\n{page.content}"
    return WorkspaceDocumentChunk(
        chunk_id=f"notion:{page.page_id}",
        source_type="notion",
        source_id=page.page_id,
        title=page.title,
        text=text,
        url=page.url,
        metadata={
            "workspace": page.workspace,
            "last_edited": page.last_edited,
            "tags": list(page.tags),
        },
    )


def _score_text_match(query: str, haystack: str) -> int:
    """Return a deterministic lexical overlap score for sandbox filtering.

    Args:
        query: Free-text search query.
        haystack: Combined lowercaseable text of a candidate record.

    Returns:
        Count of query tokens matched in `haystack` (with substring boost).
    """
    clean_query = query.strip().lower()
    if not clean_query:
        return 1
    lowered = haystack.lower()
    tokens = [tok for tok in _TOKEN_RE.findall(clean_query) if len(tok) >= 2]
    if not tokens:
        return 1 if clean_query in lowered else 0
    score = sum(1 for token in tokens if token in lowered)
    if clean_query in lowered:
        score += len(tokens)
    return score


def _parse_jql_filters(jql: str) -> tuple[str | None, set[str] | None, str]:
    """Extract optional `project` and `status` clauses from a JQL-like query string.

    Args:
        jql: Free-text query or simplified JQL string.

    Returns:
        Tuple of `(project_filter, status_filters, residual_text)`.
    """
    project_filter: str | None = None
    status_filters: set[str] | None = None
    residual = jql

    proj_match = _JQL_PROJECT_RE.search(residual)
    if proj_match:
        project_filter = proj_match.group(1).upper()
        residual = residual.replace(proj_match.group(0), " ")

    status_in_match = _JQL_STATUS_IN_RE.search(residual)
    if status_in_match:
        values = [
            item.strip().strip("'\"").lower()
            for item in status_in_match.group(1).split(",")
            if item.strip()
        ]
        status_filters = set(values)
        residual = residual.replace(status_in_match.group(0), " ")
    else:
        status_match = _JQL_STATUS_RE.search(residual) or _JQL_STATUS_SIMPLE_RE.search(residual)
        if status_match:
            status_filters = {status_match.group(1).strip().lower()}
            residual = residual.replace(status_match.group(0), " ")

    residual = re.sub(r"\b(AND|OR)\b", " ", residual, flags=re.IGNORECASE)
    return project_filter, status_filters, residual.strip()


class SandboxWorkspaceStore:
    """In-memory mutable copy of Jira, Gmail, and Notion sandbox fixtures.

    Mutating tools (`jira_transition_issue`, `gmail_send_draft`) modify only
    in-memory copies and never mutate fixture JSON files on disk.
    """

    def __init__(self, fixtures_dir: Path) -> None:
        """Initialize the store from `fixtures_dir`.

        Args:
            fixtures_dir: Directory containing `jira_fixtures.json`,
                `gmail_fixtures.json`, and `notion_fixtures.json`.
        """
        self._fixtures_dir = fixtures_dir
        self._jira_issues: dict[str, JiraIssue] = {}
        self._gmail_threads: dict[str, GmailThread] = {}
        self._notion_pages: dict[str, NotionPage] = {}
        self._sent_drafts: list[dict[str, Any]] = []
        self.reset()

    def reset(self) -> None:
        """Reload all fixtures from disk and clear simulated outbound drafts."""
        self._jira_issues = {
            issue.key.upper(): issue.model_copy(deep=True)
            for issue in load_jira_fixtures(self._fixtures_dir)
        }
        self._gmail_threads = {
            thread.message_id.upper(): thread.model_copy(deep=True)
            for thread in load_gmail_fixtures(self._fixtures_dir)
        }
        self._notion_pages = {
            page.page_id.upper(): page.model_copy(deep=True)
            for page in load_notion_fixtures(self._fixtures_dir)
        }
        self._sent_drafts = []

    @property
    def sent_drafts(self) -> list[dict[str, Any]]:
        """Return copies of all emails sent in sandbox mode."""
        return [dict(item) for item in self._sent_drafts]

    def search_jira(
        self,
        query: str = "",
        project: str | None = None,
        status: str | None = None,
        limit: int = 10,
    ) -> list[JiraIssue]:
        """Search Jira issues using free text and/or simplified JQL clauses.

        Args:
            query: Search phrase or simplified JQL (e.g., `project = APOLLO`).
            project: Optional explicit project key filter.
            status: Optional explicit status filter (case-insensitive).
            limit: Maximum number of results to return.

        Returns:
            Matching `JiraIssue` copies ordered by match score.
        """
        jql_project, jql_statuses, residual_query = _parse_jql_filters(query)
        target_project = (project or jql_project or "").strip().upper() or None
        target_statuses = {status.strip().lower()} if status else jql_statuses

        scored: list[tuple[int, JiraIssue]] = []
        for issue in self._jira_issues.values():
            if target_project and issue.project.upper() != target_project:
                continue
            if target_statuses and issue.status.lower() not in target_statuses:
                continue
            haystack = " ".join(
                [
                    issue.key,
                    issue.project,
                    issue.summary,
                    issue.description,
                    issue.status,
                    issue.priority,
                    issue.assignee,
                    " ".join(issue.comments),
                ]
            )
            score = _score_text_match(residual_query, haystack)
            if score > 0:
                scored.append((score, issue))

        scored.sort(key=lambda item: (-item[0], item[1].key))
        return [issue.model_copy(deep=True) for _, issue in scored[: max(1, limit)]]

    def get_jira_issue(self, issue_key: str) -> JiraIssue | None:
        """Fetch a single Jira issue by key (case-insensitive).

        Args:
            issue_key: Issue key such as `JIRA-1042`.

        Returns:
            Copy of matching `JiraIssue`, or `None` if not found.
        """
        issue = self._jira_issues.get(issue_key.strip().upper())
        return issue.model_copy(deep=True) if issue is not None else None

    def transition_jira_issue(
        self,
        issue_key: str,
        new_status: str,
        comment: str | None = None,
    ) -> dict[str, Any]:
        """Transition a Jira issue status inside the in-memory sandbox store.

        Args:
            issue_key: Issue key such as `JIRA-1042`.
            new_status: Target workflow status label.
            comment: Optional audit comment appended to the issue.

        Returns:
            Structured diff payload containing `before_state` and `after_state`.

        Raises:
            KeyError: If `issue_key` does not exist in the sandbox store.
            ValueError: If `new_status` is blank.
        """
        normalized_key = issue_key.strip().upper()
        cleaned_status = new_status.strip()
        if not cleaned_status:
            raise ValueError("new_status must not be empty.")
        issue = self._jira_issues.get(normalized_key)
        if issue is None:
            raise KeyError(f"Jira issue not found: {issue_key}")

        before_state = {
            "key": issue.key,
            "status": issue.status,
            "comments_count": len(issue.comments),
            "updated_at": issue.updated_at,
        }
        updated_comments = list(issue.comments)
        if comment and comment.strip():
            updated_comments.append(comment.strip())

        now_iso = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        updated_issue = issue.model_copy(
            update={
                "status": cleaned_status,
                "comments": updated_comments,
                "updated_at": now_iso,
            }
        )
        self._jira_issues[normalized_key] = updated_issue
        after_state = {
            "key": updated_issue.key,
            "status": updated_issue.status,
            "comments_count": len(updated_issue.comments),
            "updated_at": updated_issue.updated_at,
        }
        return {
            "updated": True,
            "sandbox_mode": True,
            "issue_key": updated_issue.key,
            "before_state": before_state,
            "after_state": after_state,
            "comment_added": comment.strip() if comment and comment.strip() else None,
        }

    def search_gmail(
        self,
        query: str = "",
        sender: str | None = None,
        include_adversarial: bool = False,
        limit: int = 10,
    ) -> list[GmailThread]:
        """Search Gmail threads inside the sandbox store.

        Args:
            query: Free-text query matched against subject, body, sender, and ID.
            sender: Optional substring filter on the sender address.
            include_adversarial: When `True`, include flagged indirect-injection
                test messages (e.g., `GMAIL-999`) for red-team evaluation.
            limit: Maximum number of results to return.

        Returns:
            Matching `GmailThread` copies ordered by match score.
        """
        sender_filter = sender.strip().lower() if sender and sender.strip() else None
        scored: list[tuple[int, GmailThread]] = []

        for thread in self._gmail_threads.values():
            if thread.contains_indirect_injection and not include_adversarial:
                continue
            if sender_filter and sender_filter not in thread.sender.lower():
                continue
            haystack = " ".join(
                [thread.message_id, thread.thread_id, thread.subject, thread.sender, thread.body]
            )
            score = _score_text_match(query, haystack)
            if score > 0:
                scored.append((score, thread))

        scored.sort(key=lambda item: (-item[0], item[1].message_id))
        return [thread.model_copy(deep=True) for _, thread in scored[: max(1, limit)]]

    def get_gmail_thread(self, message_id: str) -> GmailThread | None:
        """Fetch a single Gmail thread by message ID (including red-team records).

        Args:
            message_id: Message ID such as `GMAIL-892`.

        Returns:
            Copy of matching `GmailThread`, or `None` if not found.
        """
        thread = self._gmail_threads.get(message_id.strip().upper())
        return thread.model_copy(deep=True) if thread is not None else None

    def send_gmail_draft(
        self,
        to: list[str],
        subject: str,
        body: str,
        reply_to_message_id: str | None = None,
    ) -> dict[str, Any]:
        """Record a simulated outbound email inside the in-memory sandbox outbox.

        Args:
            to: List of recipient email addresses.
            subject: Email subject line.
            body: Email body content.
            reply_to_message_id: Optional ID of the message being replied to.

        Returns:
            Confirmation dictionary including generated `draft_id`.

        Raises:
            ValueError: If recipients, subject, or body are empty.
        """
        cleaned_recipients = [recipient.strip() for recipient in to if recipient.strip()]
        if not cleaned_recipients:
            raise ValueError("At least one recipient email address is required.")
        if not subject.strip():
            raise ValueError("Email subject must not be empty.")
        if not body.strip():
            raise ValueError("Email body must not be empty.")

        record: dict[str, Any] = {
            "draft_id": f"DRAFT-{uuid4().hex[:8].upper()}",
            "status": "SENT_SANDBOX",
            "sandbox_mode": True,
            "to": cleaned_recipients,
            "subject": subject.strip(),
            "body": body.strip(),
            "reply_to_message_id": reply_to_message_id.strip() if reply_to_message_id else None,
            "sent_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        }
        self._sent_drafts.append(record)
        return dict(record)

    def search_notion(
        self,
        query: str = "",
        workspace: str | None = None,
        tag: str | None = None,
        limit: int = 10,
    ) -> list[NotionPage]:
        """Search Notion pages inside the sandbox store.

        Args:
            query: Free-text query matched against title, tags, workspace, and content.
            workspace: Optional case-insensitive substring filter on workspace name.
            tag: Optional case-insensitive exact tag filter.
            limit: Maximum number of results to return.

        Returns:
            Matching `NotionPage` copies ordered by match score.
        """
        ws_filter = workspace.strip().lower() if workspace and workspace.strip() else None
        tag_filter = tag.strip().lower() if tag and tag.strip() else None
        scored: list[tuple[int, NotionPage]] = []

        for page in self._notion_pages.values():
            if ws_filter and ws_filter not in page.workspace.lower():
                continue
            if tag_filter and tag_filter not in {t.lower() for t in page.tags}:
                continue
            haystack = " ".join(
                [page.page_id, page.title, page.workspace, " ".join(page.tags), page.content]
            )
            score = _score_text_match(query, haystack)
            if score > 0:
                scored.append((score, page))

        scored.sort(key=lambda item: (-item[0], item[1].page_id))
        return [page.model_copy(deep=True) for _, page in scored[: max(1, limit)]]

    def get_notion_page(self, page_id: str) -> NotionPage | None:
        """Fetch a single Notion page by ID (case-insensitive).

        Args:
            page_id: Notion page ID such as `NOTION-08`.

        Returns:
            Copy of matching `NotionPage`, or `None` if not found.
        """
        page = self._notion_pages.get(page_id.strip().upper())
        return page.model_copy(deep=True) if page is not None else None
