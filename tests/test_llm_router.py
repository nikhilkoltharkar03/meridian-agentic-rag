"""Unit tests for deterministic routing and the 4-tier LLM failover router."""

from dataclasses import dataclass

import pytest

from src.agents.llm_router import (
    FourTierLLMRouter,
    classify_query_deterministic,
    extract_source_scope,
)
from src.config import Settings
from src.mcp.schemas import WorkspaceDocumentChunk


@dataclass
class _FakeProvider:
    tier: str
    provider: str
    model: str
    response: str | None = None
    error: Exception | None = None
    calls: int = 0

    async def ainvoke(self, prompt: str, *, system_prompt: str, max_tokens: int) -> str:
        self.calls += 1
        if self.error is not None:
            raise self.error
        return self.response or ""


def test_extract_source_scope_and_deterministic_routing() -> None:
    """Verify @source extraction and rule-first routing across all DAG paths."""
    scope, cleaned = extract_source_scope("Summarize @Jira and @gmail blockers for Apollo")
    assert scope == ["gmail", "jira"]
    assert cleaned == "Summarize and blockers for Apollo"

    route, _, reason, action = classify_query_deterministic("Hello!")
    assert route == "DIRECT"
    assert reason == "conversational_greeting"
    assert action is None

    route, sub_queries, _, action = classify_query_deterministic(
        "Compare JIRA-1042 and NOTION-08 impact on release"
    )
    assert route == "MULTI_HOP_MCP"
    assert sub_queries == ["JIRA-1042", "NOTION-08"]
    assert action is None

    route, _, _, action = classify_query_deterministic(
        "Transition JIRA-1042 to Escalated / Blocked because of lock contention"
    )
    assert route == "MULTI_HOP_MCP"
    assert action is not None
    assert action.tool_name == "jira_transition_issue"
    assert action.target_id == "JIRA-1042"
    assert action.arguments["new_status"] == "Escalated / Blocked"

    route, _, _, action = classify_query_deterministic(
        "Send an email to release ops about Apollo",
        raw_query_for_action="Send an email to release-ops@company.internal about Apollo",
    )
    assert route == "MULTI_HOP_MCP"
    assert action is not None
    assert action.tool_name == "gmail_send_draft"
    assert action.arguments["to"] == ["release-ops@company.internal"]


@pytest.mark.asyncio
async def test_four_tier_router_fails_over_cleanly() -> None:
    """Router advances across failed tiers (429 / timeout) until a healthy tier answers."""
    t1 = _FakeProvider("tier1_groq", "groq", "llama-3.3-70b-versatile", error=RuntimeError("429"))
    t2 = _FakeProvider(
        "tier2_gemini", "gemini", "gemini-3.5-flash-lite", error=TimeoutError("timeout")
    )
    t3 = _FakeProvider(
        "tier3_openrouter", "openrouter", "openrouter/free", response="OK [JIRA-1042]"
    )
    t4 = _FakeProvider("tier4_ollama_local", "ollama", "meridian-3b-qlora", response="LOCAL")

    router = FourTierLLMRouter(
        settings=Settings(),
        synthesis_providers=[t1, t2, t3, t4],
    )
    res = await router.generate("Status?", system_prompt="Be grounded.")
    assert res.content == "OK [JIRA-1042]"
    assert res.tier == "tier3_openrouter"
    assert res.fallback_triggered is True
    assert len(res.errors) == 2
    assert t4.calls == 0


@pytest.mark.asyncio
async def test_four_tier_router_offline_extractive_fallback() -> None:
    """When all 4 tiers fail, router produces a grounded extractive fallback summary."""
    failing = _FakeProvider(
        "tier1_groq", "groq", "llama-3.3-70b-versatile", error=RuntimeError("down")
    )
    chunk = WorkspaceDocumentChunk(
        chunk_id="notion:NOTION-08",
        source_type="notion",
        source_id="NOTION-08",
        title="Q4 Infrastructure & FinOps Cap",
        text="[NOTION-08] Q4 Cap\nApproved Q4 cloud infrastructure cap is $18,500/month.",
        url="https://notion.so/enterprise/NOTION-08",
    )
    router = FourTierLLMRouter(settings=Settings(), synthesis_providers=[failing])
    res = await router.generate(
        "What is the Q4 cap?",
        system_prompt="Be grounded.",
        fallback_chunks=[chunk],
        fallback_query="Q4 cap",
    )
    assert res.tier == "offline_extractive"
    assert "[NOTION-08]." in res.content
    assert "$18,500/month" in res.content


def test_four_tier_router_prefer_local_slm_moves_ollama_first() -> None:
    """Setting `prefer_local_slm=True` puts Tier 4 local SLM at index 0."""
    router = FourTierLLMRouter(settings=Settings(prefer_local_slm=True))
    assert router._synthesis_providers[0].tier == "tier4_ollama_local"
    assert router._fast_providers[0].tier == "tier4_ollama_local"
