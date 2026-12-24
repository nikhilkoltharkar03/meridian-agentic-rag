"""CLI script to seed ChromaDB with normalized sandbox workspace fixtures.

Usage:
    uv run python -m src.retrieval.seed_index
"""

import logging

from src.config import get_settings
from src.mcp.schemas import load_all_sandbox_documents
from src.retrieval.embeddings import FastEmbedProvider
from src.retrieval.vector_store import ChromaVectorStore

logger = logging.getLogger(__name__)


def seed_sandbox_index(*, reset: bool = False) -> int:
    """Load sandbox fixtures, embed with FastEmbed, and upsert into ChromaDB.

    Args:
        reset: When `True`, clears the target collection before indexing.

    Returns:
        Number of normalized document chunks indexed.
    """
    settings = get_settings()
    chunks = load_all_sandbox_documents(settings.mcp_fixtures_dir)
    if not chunks:
        logger.warning("No sandbox documents found in %s", settings.mcp_fixtures_dir)
        return 0

    store = ChromaVectorStore(
        persist_dir=settings.chroma_persist_dir,
        collection_name=settings.chroma_collection_name,
    )
    if reset:
        store.reset()

    embedder = FastEmbedProvider(model_name=settings.fastembed_model_name)
    embeddings = embedder.embed_documents([chunk.text for chunk in chunks])
    indexed = store.upsert_documents(chunks, embeddings)
    logger.info(
        "Seeded %d documents into collection '%s' at '%s'.",
        indexed,
        settings.chroma_collection_name,
        settings.chroma_persist_dir,
    )
    return indexed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    count = seed_sandbox_index()
    print(f"Indexed {count} sandbox workspace documents into ChromaDB.")
