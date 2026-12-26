"""Hybrid retrieval, reranking, vector storage, and semantic response caching."""

from src.retrieval.embeddings import EmbeddingService, FastEmbedProvider
from src.retrieval.fusion import (
    BM25Index,
    compute_crag_relevance,
    reciprocal_rank_fusion,
    tokenize_for_bm25,
)
from src.retrieval.hybrid import HybridRetriever
from src.retrieval.ingest import chunk_text, extract_text_from_upload, ingest_document
from src.retrieval.reranker import FlashRankReranker, RerankerService
from src.retrieval.schemas import (
    CachedResponse,
    RankedCandidate,
    RetrievalResult,
    RetrievalTimings,
)
from src.retrieval.semantic_cache import SemanticCache
from src.retrieval.vector_store import ChromaVectorStore
from src.retrieval.vectors import project_embeddings_3d

__all__ = [
    "BM25Index",
    "CachedResponse",
    "ChromaVectorStore",
    "EmbeddingService",
    "FastEmbedProvider",
    "FlashRankReranker",
    "HybridRetriever",
    "RankedCandidate",
    "RerankerService",
    "RetrievalResult",
    "RetrievalTimings",
    "SemanticCache",
    "chunk_text",
    "compute_crag_relevance",
    "extract_text_from_upload",
    "ingest_document",
    "project_embeddings_3d",
    "reciprocal_rank_fusion",
    "tokenize_for_bm25",
]
