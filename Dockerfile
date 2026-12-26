# Meridian Enterprise Agentic RAG Backend
# Optimized for Hugging Face Spaces Docker CPU Basic (16 GB RAM Free Tier, port 7860)
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_SYSTEM_PYTHON=1 \
    PORT=7860 \
    APP_ENV=production \
    MCP_SANDBOX_MODE=true \
    CHECKPOINTER_TYPE=sqlite \
    SQLITE_CHECKPOINT_PATH=/app/data/checkpoints.sqlite \
    CHROMA_PERSIST_DIR=/app/data/chroma_db

WORKDIR /app

# Install minimal system dependencies for builds and health checks
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast, deterministic lockfile installs
COPY --from=ghcr.io/astral-sh/uv:0.6 /uv /bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra retrieval --extra agents

COPY src/ ./src/
COPY data/ ./data/

# Non-root user compatible with Hugging Face Spaces runtime (UID 1000)
RUN useradd -m -u 1000 meridian && mkdir -p /app/data && chown -R meridian:meridian /app
USER meridian

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD curl -f http://127.0.0.1:7860/api/v1/health || exit 1

CMD ["sh", "-c", "uv run --frozen --no-sync uvicorn src.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
