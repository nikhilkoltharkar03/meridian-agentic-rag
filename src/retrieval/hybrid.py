"""End-to-end hybrid retriever combining dense search, BM25, RRF, and reranking."""

from time import perf_counter

from src.mcp.schemas import WorkspaceDocumentChunk
from src.retrieval.embeddings import EmbeddingService
from src.retrieval.fusion import (
    BM25Index,
    compute_crag_relevance,
    reciprocal_rank_fusion,
)
from src.retrieval.reranker import RerankerService
from src.retrieval.schemas import RankedCandidate, RetrievalResult, RetrievalTimings
from src.retrieval.vector_store import ChromaVectorStore


class HybridRetriever:
    """Orchestrates Dense + BM25 + RRF (k=60) + Cross-Encoder Reranking + CRAG gate.

    Uses the calibrated FlashRank cross-encoder score directly for CRAG grading
    so relevance gating requires zero LLM API calls.
    """

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        embedder: EmbeddingService,
        reranker: RerankerService | None = None,
        *,
        rrf_k: int = 60,
        top_k_candidates: int = 50,
        top_k_final: int = 5,
        crag_threshold: float = 0.70,
    ) -> None:
        """Initialize the hybrid retriever and build the in-memory BM25 index.

        Args:
            vector_store: Persistent ChromaDB dense vector store.
            embedder: Dense embedding provider matching stored index dimensions.
            reranker: Optional pairwise cross-encoder reranker (e.g., FlashRank).
            rrf_k: Smoothing constant for Reciprocal Rank Fusion.
            top_k_candidates: Candidate count retrieved from each path before fusion.
            top_k_final: Final chunk count returned after reranking.
            crag_threshold: Minimum top-3 mean relevance score to pass CRAG gating.
        """
        self._vector_store = vector_store
        self._embedder = embedder
        self._reranker = reranker
        self._rrf_k = rrf_k
        self._top_k_candidates = top_k_candidates
        self._top_k_final = top_k_final
        self._crag_threshold = crag_threshold
        self._bm25 = BM25Index(self._vector_store.get_all_documents())

    @property
    def document_count(self) -> int:
        """Return total indexed document chunks in the backing ChromaDB store."""
        return self._vector_store.count()

    def list_documents(self) -> list[WorkspaceDocumentChunk]:
        """Return all document chunks currently indexed in ChromaDB."""
        return self._vector_store.get_all_documents()

    def list_documents_with_embeddings(
        self,
    ) -> tuple[list[WorkspaceDocumentChunk], list[list[float]]]:
        """Return all indexed document chunks together with their dense vectors."""
        return self._vector_store.get_all_with_embeddings()

    def embed_query(self, query: str) -> list[float]:
        """Embed a query string using the retriever's active embedding provider."""
        return self._embedder.embed_query(query)

    def ingest_chunks(self, chunks: list[WorkspaceDocumentChunk]) -> int:
        """Embed `chunks`, upsert into ChromaDB, and rebuild the in-memory BM25 index.

        Args:
            chunks: Normalized chunks ready for dense + sparse indexing.

        Returns:
            Number of chunks upserted.
        """
        if not chunks:
            return 0
        embeddings = self._embedder.embed_documents([chunk.text for chunk in chunks])
        count = self._vector_store.upsert_documents(chunks, embeddings)
        self.refresh_bm25()
        return count

    def delete_source(self, source_id: str) -> int:
        """Delete every chunk belonging to `source_id` and refresh BM25.

        Args:
            source_id: Logical document ID such as `DOC-101`.

        Returns:
            Number of chunks removed.
        """
        target = source_id.strip().upper()
        to_delete = [
            chunk.chunk_id
            for chunk in self._vector_store.get_all_documents()
            if chunk.source_id.upper() == target
        ]
        if not to_delete:
            return 0
        removed = self._vector_store.delete_by_ids(to_delete)
        self.refresh_bm25()
        return removed

    def refresh_bm25(self, chunks: list[WorkspaceDocumentChunk] | None = None) -> int:
        """Rebuild the in-memory BM25 index after new documents are ingested.

        Args:
            chunks: Optional preloaded chunks; if omitted, reads from ChromaDB.

        Returns:
            Number of documents indexed in BM25.
        """
        docs = chunks if chunks is not None else self._vector_store.get_all_documents()
        self._bm25 = BM25Index(docs)
        return len(self._bm25)

    def search(
        self,
        query: str,
        *,
        source_types: set[str] | None = None,
        top_k: int | None = None,
    ) -> RetrievalResult:
        """Run full hybrid search, RRF fusion, reranking, and CRAG scoring.

        Args:
            query: Sanitized user search query.
            source_types: Optional source scope (e.g., `{"jira", "gmail"}`).
            top_k: Optional override for final returned chunk count.

        Returns:
            `RetrievalResult` containing final ranked candidates, per-stage
            previews for UI inspection, CRAG pass/fail metadata, and latencies.
        """
        final_k = top_k if top_k is not None else self._top_k_final
        total_start = perf_counter()

        # Stage 1A: Dense Vector Search (FastEmbed + ChromaDB)
        t0 = perf_counter()
        query_embedding = self._embedder.embed_query(query)
        dense_raw = self._vector_store.query_dense(
            query_embedding=query_embedding,
            top_k=self._top_k_candidates,
            source_types=source_types,
        )
        dense_ms = (perf_counter() - t0) * 1000.0

        # Stage 1B: Sparse Keyword Search (BM25Okapi)
        t1 = perf_counter()
        sparse_raw = self._bm25.search(
            query=query,
            top_k=self._top_k_candidates,
            source_types=source_types,
        )
        sparse_ms = (perf_counter() - t1) * 1000.0

        # Stage 2: Reciprocal Rank Fusion (k=60)
        t2 = perf_counter()
        fused = reciprocal_rank_fusion(
            dense_results=dense_raw,
            sparse_results=sparse_raw,
            k=self._rrf_k,
            top_k=self._top_k_candidates,
        )
        fusion_ms = (perf_counter() - t2) * 1000.0

        # Stage 3: Pairwise Cross-Encoder Reranking (FlashRank)
        t3 = perf_counter()
        if self._reranker is not None and fused:
            final_candidates = self._reranker.rerank(
                query=query,
                candidates=fused,
                top_k=final_k,
            )
        else:
            final_candidates = fused[:final_k]
        rerank_ms = (perf_counter() - t3) * 1000.0

        avg_relevance = compute_crag_relevance(final_candidates, top_n=3)
        total_ms = (perf_counter() - total_start) * 1000.0

        dense_top = [
            RankedCandidate(chunk=chunk, dense_rank=rank, dense_score=score)
            for rank, (chunk, score) in enumerate(dense_raw[:5], start=1)
        ]
        sparse_top = [
            RankedCandidate(chunk=chunk, sparse_rank=rank, sparse_score=score)
            for rank, (chunk, score) in enumerate(sparse_raw[:5], start=1)
        ]

        return RetrievalResult(
            query=query,
            candidates=final_candidates,
            dense_top=dense_top,
            sparse_top=sparse_top,
            total_candidates_fused=len(fused),
            average_relevance_score=round(avg_relevance, 4),
            crag_threshold=self._crag_threshold,
            crag_passed=avg_relevance >= self._crag_threshold,
            timings=RetrievalTimings(
                dense_ms=round(dense_ms, 2),
                sparse_ms=round(sparse_ms, 2),
                fusion_ms=round(fusion_ms, 2),
                rerank_ms=round(rerank_ms, 2),
                total_ms=round(total_ms, 2),
            ),
        )
