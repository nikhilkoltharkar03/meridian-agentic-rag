"""Rule-first adaptive router and 4-tier quota-optimized LLM failover engine."""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from pydantic import BaseModel, Field

from src.agents.state import ProposedAction, RouteDecision
from src.config import Settings, get_settings
from src.mcp.schemas import WorkspaceDocumentChunk

logger = logging.getLogger(__name__)

LLMTask = Literal["synthesis", "fast"]

_SCOPE_TAG_RE = re.compile(r"@(jira|gmail|notion)\b", re.IGNORECASE)
_JIRA_KEY_RE = re.compile(r"\bJIRA-\d+\b", re.IGNORECASE)
_GMAIL_ID_RE = re.compile(r"\bGMAIL-\d+\b", re.IGNORECASE)
_NOTION_ID_RE = re.compile(r"\bNOTION-\d+\b", re.IGNORECASE)
_EMAIL_ADDR_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_TRANSITION_RE = re.compile(
    r"\b(?:transition|mark|move|set|update)\s+(JIRA-\d+)\s+(?:to|as|status\s+to)\s+"
    r"['\"]?([A-Za-z0-9 /_-]{2,40}?)['\"]?(?:\s+(?:because|due|with|since|for|and)\b|[.!?]|$)",
    re.IGNORECASE,
)
_SEND_EMAIL_RE = re.compile(
    r"\b(?:send|email|mail)\s+(?:an?\s+)?(?:email|draft|message|update)\s+to\s+",
    re.IGNORECASE,
)
_GREETING_RE = re.compile(
    r"^\s*(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|thanks|thank\s+you|bye)[!.?,\s]*$",
    re.IGNORECASE,
)


class LLMInvocationResult(BaseModel):
    """Structured output and failover trace returned by `FourTierLLMRouter`."""

    content: str
    tier: str
    provider: str
    model: str
    latency_ms: float = 0.0
    fallback_triggered: bool = False
    errors: list[str] = Field(default_factory=list)


class LLMProviderProtocol(Protocol):
    """Protocol implemented by cloud/local LLM tier adapters and test fakes."""

    tier: str
    provider: str
    model: str

    async def ainvoke(self, prompt: str, *, system_prompt: str, max_tokens: int) -> str:
        """Generate a completion string for the given prompt and token budget."""


@dataclass
class LangChainTierAdapter:
    """Lazy-loading adapter wrapping LangChain chat models for each failover tier."""

    tier: str
    provider: str
    model: str
    api_key: str = ""
    base_url: str | None = None
    temperature: float = 0.0
    timeout_sec: float = 15.0

    def _build_client(self, max_tokens: int):
        if self.provider == "groq":
            from langchain_groq import ChatGroq

            if not self.api_key:
                raise RuntimeError("GROQ_API_KEY is not configured.")
            return ChatGroq(
                model=self.model,
                api_key=self.api_key,
                temperature=self.temperature,
                timeout=self.timeout_sec,
                max_tokens=max_tokens,
                max_retries=0,
            )
        if self.provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            if not self.api_key:
                raise RuntimeError("GOOGLE_API_KEY is not configured.")
            return ChatGoogleGenerativeAI(
                model=self.model,
                google_api_key=self.api_key,
                temperature=self.temperature,
                timeout=self.timeout_sec,
                max_output_tokens=max_tokens,
                max_retries=0,
            )
        if self.provider in {"openrouter", "ollama"}:
            from langchain_openai import ChatOpenAI

            resolved_key = self.api_key or ("ollama" if self.provider == "ollama" else "")
            if not resolved_key:
                raise RuntimeError(f"{self.provider.upper()} API key is not configured.")
            return ChatOpenAI(
                model=self.model,
                api_key=resolved_key,
                base_url=self.base_url,
                temperature=self.temperature,
                timeout=self.timeout_sec,
                max_tokens=max_tokens,
                max_retries=0,
            )
        raise RuntimeError(f"Unsupported LLM provider: {self.provider}")

    async def ainvoke(self, prompt: str, *, system_prompt: str, max_tokens: int) -> str:
        """Invoke the configured LangChain chat model and return text content."""
        from langchain_core.messages import HumanMessage, SystemMessage

        client = self._build_client(max_tokens=max_tokens)
        messages = [SystemMessage(content=system_prompt), HumanMessage(content=prompt)]
        response = await client.ainvoke(messages)
        content = response.content
        if isinstance(content, list):
            parts = [
                part.get("text", "") if isinstance(part, dict) else str(part) for part in content
            ]
            return "".join(parts).strip()
        return str(content).strip()


def extract_source_scope(query: str) -> tuple[list[str], str]:
    """Extract explicit `@jira`, `@gmail`, and `@notion` scope tags from a query.

    Args:
        query: User query text possibly containing source tags.

    Returns:
        Tuple `(sorted_unique_sources, query_without_tags)`.
    """
    tags = sorted({match.group(1).lower() for match in _SCOPE_TAG_RE.finditer(query)})
    cleaned = _SCOPE_TAG_RE.sub("", query)
    cleaned = " ".join(cleaned.split())
    return tags, cleaned


def classify_query_deterministic(
    query: str,
    *,
    raw_query_for_action: str | None = None,
) -> tuple[RouteDecision, list[str], str, ProposedAction | None]:
    """Route queries deterministically before spending any LLM router call.

    Implements Layer 1 of the 5-Layer Quota Survival strategy:
    - Simple greetings route to `DIRECT`.
    - Mutating Jira/Gmail intents construct a structured `ProposedAction` so
      LangGraph triggers `interrupt()` deterministically.
    - Explicit ticket/email/page IDs and multi-source mentions route to
      `MULTI_HOP_MCP` with targeted sub-queries.
    - Remaining factual queries route to `RAG_SEARCH`.

    Args:
        query: Sanitized query string safe for downstream processing.
        raw_query_for_action: Optional unredacted query used strictly locally
            to extract explicit email recipient addresses for HITL approval cards
            (never sent to an LLM).

    Returns:
        Tuple `(route, sub_queries, reason, proposed_action)`.
    """
    stripped = query.strip()
    if _GREETING_RE.match(stripped):
        return "DIRECT", [], "conversational_greeting", None

    lowered = stripped.lower()
    action_source = raw_query_for_action if raw_query_for_action is not None else stripped

    transition_match = _TRANSITION_RE.search(action_source)
    if transition_match:
        issue_key = transition_match.group(1).upper()
        new_status = transition_match.group(2).strip().rstrip(".,")
        action = ProposedAction(
            tool_name="jira_transition_issue",
            target_id=issue_key,
            arguments={
                "issue_key": issue_key,
                "new_status": new_status,
                "comment": f"Requested via Meridian RAG: {stripped[:200]}",
            },
            reason=f"Transition {issue_key} to '{new_status}' (requires HITL approval).",
        )
        return "MULTI_HOP_MCP", [issue_key], "mutating_jira_intent", action

    if _SEND_EMAIL_RE.search(action_source):
        emails = _EMAIL_ADDR_RE.findall(action_source)
        target_email = emails[0] if emails else "release-ops@company.internal"
        action = ProposedAction(
            tool_name="gmail_send_draft",
            target_id=target_email,
            arguments={
                "to": [target_email],
                "subject": "Meridian RAG Update",
                "body": stripped,
            },
            reason=f"Send outbound email draft to {target_email} (requires HITL approval).",
        )
        return "MULTI_HOP_MCP", [stripped], "mutating_email_intent", action

    source_hits = sum(
        1
        for pattern in (
            r"\bjira\b|\bticket\b|\bissue\b|\bblocker\b",
            r"\bgmail\b|\bemail\b|\bthread\b|\bdba\b",
            r"\bnotion\b|\brunbook\b|\bsop\b|\bcap\b|\bbudget\b",
        )
        if re.search(pattern, lowered)
    )
    jira_ids = [m.upper() for m in _JIRA_KEY_RE.findall(stripped)]
    gmail_ids = [m.upper() for m in _GMAIL_ID_RE.findall(stripped)]
    notion_ids = [m.upper() for m in _NOTION_ID_RE.findall(stripped)]
    explicit_ids = list(dict.fromkeys([*jira_ids, *gmail_ids, *notion_ids]))

    if source_hits >= 2 or len(explicit_ids) >= 2:
        sub_queries = explicit_ids if explicit_ids else [stripped]
        return "MULTI_HOP_MCP", sub_queries, "multi_source_or_multi_id", None

    if explicit_ids:
        return "RAG_SEARCH", [stripped], f"explicit_id:{explicit_ids[0]}", None

    return "RAG_SEARCH", [stripped], "default_grounded_rag", None


def synthesize_offline_grounded_fallback(
    query: str,
    chunks: Sequence[WorkspaceDocumentChunk],
) -> str:
    """Build a deterministic citation-grounded summary when all LLM tiers are unavailable.

    Args:
        query: Sanitized user query.
        chunks: Sanitized retrieved workspace chunks.

    Returns:
        Extractive summary citing exact chunk `source_id` values in `[SOURCE_ID]` format.
    """
    if not chunks:
        return (
            f"No verified workspace evidence was found for: {query}. "
            "Try scoping with @jira, @gmail, or @notion."
        )

    lines: list[str] = []
    for chunk in chunks[:4]:
        body_lines = [line.strip() for line in chunk.text.splitlines() if line.strip()]
        snippet = body_lines[1] if len(body_lines) > 1 else body_lines[0]
        if len(snippet) > 220:
            snippet = snippet[:217].rstrip() + "..."
        snippet = snippet.rstrip(". ")
        lines.append(f"{snippet} [{chunk.source_id}].")
    return " ".join(lines)


class FourTierLLMRouter:
    """Automatic failover router across Groq -> Gemini -> OpenRouter -> Ollama local SLM.

    Enforces hard output token caps (`max_synthesis_tokens` / `150` for fast tasks)
    and supports injectable provider fakes for deterministic offline testing.
    """

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        synthesis_providers: Sequence[LLMProviderProtocol] | None = None,
        fast_providers: Sequence[LLMProviderProtocol] | None = None,
    ) -> None:
        """Initialize the 4-tier failover router.

        Args:
            settings: Optional `Settings` instance. Defaults to `get_settings()`.
            synthesis_providers: Optional override chain for final grounded synthesis.
            fast_providers: Optional override chain for query rewriting/fast chat.
        """
        self.settings = settings or get_settings()
        self._synthesis_providers = (
            list(synthesis_providers)
            if synthesis_providers is not None
            else self._default_providers(task="synthesis")
        )
        self._fast_providers = (
            list(fast_providers)
            if fast_providers is not None
            else self._default_providers(task="fast")
        )

    def _default_providers(self, *, task: LLMTask) -> list[LLMProviderProtocol]:
        s = self.settings
        groq_model = s.primary_llm_model if task == "synthesis" else s.groq_fast_model
        gemini_model = (
            s.gemini_tier1_flash_model if task == "synthesis" else s.gemini_fast_router_model
        )
        chain: list[LLMProviderProtocol] = [
            LangChainTierAdapter(
                tier="tier1_groq",
                provider="groq",
                model=groq_model,
                api_key=s.groq_api_key,
                temperature=s.llm_temperature,
                timeout_sec=s.llm_request_timeout_sec,
            ),
            LangChainTierAdapter(
                tier="tier2_gemini",
                provider="gemini",
                model=gemini_model,
                api_key=s.google_api_key,
                temperature=s.llm_temperature,
                timeout_sec=s.llm_request_timeout_sec,
            ),
            LangChainTierAdapter(
                tier="tier3_openrouter",
                provider="openrouter",
                model=s.openrouter_free_model,
                api_key=s.openrouter_api_key,
                base_url="https://openrouter.ai/api/v1",
                temperature=s.llm_temperature,
                timeout_sec=s.llm_request_timeout_sec,
            ),
            LangChainTierAdapter(
                tier="tier4_ollama_local",
                provider="ollama",
                model=s.local_slm_model,
                api_key="ollama",
                base_url=s.ollama_base_url,
                temperature=s.llm_temperature,
                timeout_sec=s.llm_request_timeout_sec,
            ),
        ]
        if s.prefer_local_slm:
            chain.insert(0, chain.pop())
        return chain

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str,
        task: LLMTask = "synthesis",
        max_tokens: int | None = None,
        fallback_chunks: Sequence[WorkspaceDocumentChunk] | None = None,
        fallback_query: str = "",
        allow_extractive_fallback: bool = True,
    ) -> LLMInvocationResult:
        """Invoke the first healthy provider in the 4-tier failover chain.

        Args:
            prompt: User or grounded context prompt.
            system_prompt: System instructions enforcing citation format.
            task: `"synthesis"` (capped at `max_synthesis_tokens`) or `"fast"` (capped at 150).
            max_tokens: Optional explicit token cap override.
            fallback_chunks: Optional clean chunks used for offline extractive fallback
                if every cloud/local provider fails.
            fallback_query: Query string passed to offline extractive fallback.
            allow_extractive_fallback: When `False`, raises `RuntimeError` if all tiers fail.

        Returns:
            `LLMInvocationResult` containing output text, tier metadata, and error trace.
        """
        providers = self._synthesis_providers if task == "synthesis" else self._fast_providers
        token_cap = (
            max_tokens
            if max_tokens is not None
            else (self.settings.max_synthesis_tokens if task == "synthesis" else 150)
        )

        errors: list[str] = []
        for idx, provider in enumerate(providers):
            start = time.perf_counter()
            try:
                content = await provider.ainvoke(
                    prompt, system_prompt=system_prompt, max_tokens=token_cap
                )
                if not content.strip():
                    raise RuntimeError("Provider returned an empty response.")
                latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
                return LLMInvocationResult(
                    content=content.strip(),
                    tier=provider.tier,
                    provider=provider.provider,
                    model=provider.model,
                    latency_ms=latency_ms,
                    fallback_triggered=idx > 0,
                    errors=errors,
                )
            except Exception as exc:
                msg = f"{provider.tier} ({provider.model}): {exc}"
                errors.append(msg)
                logger.warning("LLM tier failover triggered: %s", msg)

        if not allow_extractive_fallback:
            raise RuntimeError("All 4 LLM tiers failed: " + " | ".join(errors))

        if fallback_chunks is not None:
            content = synthesize_offline_grounded_fallback(
                fallback_query or prompt, fallback_chunks
            )
        else:
            content = (
                "Hello! All external and local LLM providers are currently unavailable. "
                "Ask a workspace question about Jira, Gmail, or Notion to run offline retrieval."
            )
        return LLMInvocationResult(
            content=content,
            tier="offline_extractive",
            provider="local_extractive",
            model="extractive-fallback",
            latency_ms=0.0,
            fallback_triggered=True,
            errors=errors,
        )
