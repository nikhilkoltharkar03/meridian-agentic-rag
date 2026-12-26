"""Pydantic v2 schemas and deterministic fixture loaders for MCP sandbox mode."""

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, TypeAdapter


class JiraIssue(BaseModel):
    """Schema representing a Jira issue retrieved via MCP or sandbox fixtures."""

    key: str = Field(..., min_length=2)
    project: str
    summary: str
    description: str
    status: str
    priority: str
    assignee: str
    updated_at: str
    comments: list[str] = Field(default_factory=list)
    url: str


class GmailThread(BaseModel):
    """Schema representing a Gmail email message/thread retrieved via MCP."""

    message_id: str = Field(..., min_length=2)
    thread_id: str
    subject: str
    sender: str
    recipients: list[str] = Field(default_factory=list)
    timestamp: str
    body: str
    url: str
    contains_indirect_injection: bool = False


class NotionPage(BaseModel):
    """Schema representing a Notion workspace page retrieved via MCP."""

    page_id: str = Field(..., min_length=2)
    title: str
    workspace: str
    last_edited: str
    tags: list[str] = Field(default_factory=list)
    content: str
    url: str


class WorkspaceDocumentChunk(BaseModel):
    """Normalized document chunk indexed into ChromaDB and BM25 for hybrid search."""

    chunk_id: str
    source_type: Literal["jira", "gmail", "notion", "upload"]
    source_id: str
    title: str
    text: str
    url: str
    metadata: dict[str, Any] = Field(default_factory=dict)


def _load_typed_json[ModelT: BaseModel](file_path: Path, model_cls: type[ModelT]) -> list[ModelT]:
    """Read a JSON array file and validate every item against `model_cls`.

    Args:
        file_path: Path to the JSON fixture file.
        model_cls: Pydantic model class to validate each record against.

    Returns:
        List of validated Pydantic model instances.

    Raises:
        FileNotFoundError: If `file_path` does not exist.
        pydantic.ValidationError: If any record fails schema validation.
    """
    if not file_path.exists():
        raise FileNotFoundError(f"Sandbox fixture file not found: {file_path}")
    raw_data = json.loads(file_path.read_text(encoding="utf-8"))
    adapter = TypeAdapter(list[model_cls])  # type: ignore[valid-type]
    return adapter.validate_python(raw_data)


def load_jira_fixtures(fixtures_dir: Path) -> list[JiraIssue]:
    """Load and validate Jira sandbox fixtures.

    Args:
        fixtures_dir: Directory containing `jira_fixtures.json`.

    Returns:
        Validated list of `JiraIssue` items.
    """
    return _load_typed_json(fixtures_dir / "jira_fixtures.json", JiraIssue)


def load_gmail_fixtures(fixtures_dir: Path) -> list[GmailThread]:
    """Load and validate Gmail sandbox fixtures.

    Args:
        fixtures_dir: Directory containing `gmail_fixtures.json`.

    Returns:
        Validated list of `GmailThread` items.
    """
    return _load_typed_json(fixtures_dir / "gmail_fixtures.json", GmailThread)


def load_notion_fixtures(fixtures_dir: Path) -> list[NotionPage]:
    """Load and validate Notion sandbox fixtures.

    Args:
        fixtures_dir: Directory containing `notion_fixtures.json`.

    Returns:
        Validated list of `NotionPage` items.
    """
    return _load_typed_json(fixtures_dir / "notion_fixtures.json", NotionPage)


def load_all_sandbox_documents(fixtures_dir: Path) -> list[WorkspaceDocumentChunk]:
    """Load and normalize Jira, Gmail, and Notion fixtures into retrieval chunks.

    Note:
        Records flagged with `contains_indirect_injection=True` are excluded from
        default retrieval indexing so adversarial test payloads are evaluated
        separately in red-team tests without poisoning normal index queries.

    Args:
        fixtures_dir: Directory containing the JSON fixture files.

    Returns:
        Unified list of `WorkspaceDocumentChunk` records ready for hybrid indexing.
    """
    chunks: list[WorkspaceDocumentChunk] = []

    for issue in load_jira_fixtures(fixtures_dir):
        comments_block = "\n".join(f"- {comment}" for comment in issue.comments)
        text = (
            f"[{issue.key}] {issue.summary} (Project: {issue.project}, "
            f"Status: {issue.status}, Priority: {issue.priority}, Assignee: {issue.assignee})\n"
            f"{issue.description}"
        )
        if comments_block:
            text += f"\nComments:\n{comments_block}"
        chunks.append(
            WorkspaceDocumentChunk(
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
        )

    for thread in load_gmail_fixtures(fixtures_dir):
        if thread.contains_indirect_injection:
            continue
        text = (
            f"[{thread.message_id}] Subject: {thread.subject}\n"
            f"From: {thread.sender} | Date: {thread.timestamp}\n"
            f"{thread.body}"
        )
        chunks.append(
            WorkspaceDocumentChunk(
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
                },
            )
        )

    for page in load_notion_fixtures(fixtures_dir):
        text = f"[{page.page_id}] {page.title} (Workspace: {page.workspace})\n{page.content}"
        chunks.append(
            WorkspaceDocumentChunk(
                chunk_id=f"notion:{page.page_id}",
                source_type="notion",
                source_id=page.page_id,
                title=page.title,
                text=text,
                url=page.url,
                metadata={
                    "workspace": page.workspace,
                    "last_edited": page.last_edited,
                    "tags": page.tags,
                },
            )
        )

    return chunks
