"""Centralized application configuration using Pydantic BaseSettings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables and `.env`.

    Attributes:
        app_name: Human-readable service name.
        app_env: Active runtime environment (`development`, `test`, or `production`).
        app_host: Bind host for the FastAPI Uvicorn server.
        app_port: Bind port for the FastAPI Uvicorn server.
        log_level: Minimum logging level.
        api_bearer_token: Bearer token expected on protected API routes.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # 1. Application & Runtime Settings
    app_name: str = "Enterprise Agentic RAG System"
    app_env: Literal["development", "test", "production"] = "development"
    app_host: str = "0.0.0.0"
    app_port: int = Field(default=8000, ge=1, le=65535)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    api_bearer_token: str = "sk-enterprise-agentic-rag-dev"

    # 2. LLM Inference Providers (4-Tier Hybrid Cloud + Custom Local SLM)
    groq_api_key: str = ""
    primary_llm_model: str = "qwen/qwen3.8-27b"
    groq_fast_model: str = "qwen/qwen3.8-27b"

    google_api_key: str = ""
    gemini_tier1_flash_model: str = "gemini-3.5-flash-lite"
    gemini_fast_router_model: str = "gemini-3.5-flash-lite"

    openrouter_api_key: str = ""
    openrouter_free_model: str = "openrouter/free"

    ollama_base_url: str = "http://localhost:11434/v1"
    local_slm_model: str = "meridian-3b-qlora"
    prefer_local_slm: bool = False

    # Quota Conservation, Semantic Cache & Token Budgets
    semantic_cache_enabled: bool = True
    semantic_cache_threshold: float = 0.96
    max_synthesis_tokens: int = Field(default=600, ge=64, le=8192)
    max_context_tokens: int = Field(default=1800, ge=256, le=32768)
    llm_temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    llm_request_timeout_sec: float = Field(default=15.0, gt=0.0)
    llm_max_retries: int = Field(default=2, ge=0, le=10)

    # 3. Hybrid Retrieval, Embeddings & Reranker
    chroma_persist_dir: Path = Path("./data/chroma_db")
    chroma_collection_name: str = "enterprise_workspace_docs"
    fastembed_model_name: str = "BAAI/bge-small-en-v1.5"
    flashrank_model_name: str = "ms-marco-TinyBERT-L-2-v2"
    hybrid_rrf_k: int = Field(default=60, ge=1)
    retrieval_top_k_candidates: int = Field(default=50, ge=1, le=500)
    rerank_top_k_final: int = Field(default=5, ge=1, le=50)
    crag_relevance_threshold: float = 0.70

    # 4. Defense-in-Depth Guardrails & NLI Verification
    nli_model_name: str = "cross-encoder/nli-deberta-v3-small"
    nli_use_onnx_int8: bool = True
    nli_entailment_threshold: float = 0.95
    nli_strip_uncited: bool = True
    prompt_injection_threshold: float = 0.80
    presidio_redact_entities: str = "EMAIL_ADDRESS,PHONE_NUMBER,US_SSN,CREDIT_CARD,API_KEY"

    # 5. Model Context Protocol (MCP) Connectors & Sandbox Mode
    mcp_sandbox_mode: bool = True
    mcp_fixtures_dir: Path = Path("./data/mock_fixtures")
    mcp_tool_timeout_sec: float = Field(default=5.0, gt=0.0)

    jira_base_url: str = ""
    jira_user_email: str = ""
    jira_api_token: str = ""
    notion_api_key: str = ""
    gmail_credentials_path: Path = Path("./credentials/gmail_oauth.json")

    # 6. LangGraph Checkpointing & State Persistence
    checkpointer_type: Literal["memory", "sqlite", "postgres"] = "sqlite"
    sqlite_checkpoint_path: Path = Path("./data/checkpoints.sqlite")
    postgres_uri: str = ""

    # 7. Observability & Telemetry (LangSmith + OpenTelemetry)
    langsmith_tracing: bool = True
    langsmith_otel_enabled: bool = True
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_api_key: str = ""
    langsmith_project: str = "enterprise-agentic-rag"

    @field_validator(
        "semantic_cache_threshold",
        "crag_relevance_threshold",
        "nli_entailment_threshold",
        "prompt_injection_threshold",
    )
    @classmethod
    def validate_unit_threshold(cls, value: float) -> float:
        """Ensure normalized probability/score thresholds lie within [0.0, 1.0].

        Args:
            value: Candidate threshold value.

        Returns:
            Validated float within [0.0, 1.0].

        Raises:
            ValueError: If `value` is outside `[0.0, 1.0]`.
        """
        if not 0.0 <= value <= 1.0:
            raise ValueError(f"Threshold must be between 0.0 and 1.0, got {value}.")
        return value

    @property
    def presidio_entities_list(self) -> list[str]:
        """Parse comma-separated Presidio entity names into a clean list.

        Returns:
            List of non-empty stripped entity identifiers.
        """
        return [item.strip() for item in self.presidio_redact_entities.split(",") if item.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached singleton `Settings` instance.

    Returns:
        Cached `Settings` populated from environment variables and `.env`.
    """
    return Settings()
