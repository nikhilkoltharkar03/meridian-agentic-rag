"""Document extraction, word-safe chunking, and live ingestion into ChromaDB + BM25."""

from __future__ import annotations

import io
import re
from datetime import UTC, datetime
from pathlib import Path

from src.mcp.schemas import WorkspaceDocumentChunk
from src.retrieval.hybrid import HybridRetriever
from src.retrieval.semantic_cache import SemanticCache

SUPPORTED_EXTENSIONS = frozenset({".txt", ".md", ".pdf"})
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB
_DOC_ID_RE = re.compile(r"^DOC-(\d+)$", re.IGNORECASE)


def extract_text_from_upload(filename: str, raw_bytes: bytes) -> str:
    """Extract clean UTF-8 text from an uploaded `.txt`, `.md`, or `.pdf` file.

    Args:
        filename: Original uploaded filename including extension.
        raw_bytes: Raw file content bytes.

    Returns:
        Extracted non-empty text string.

    Raises:
        ValueError: If file type is unsupported, too large, or yields no text.
    """
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded file exceeds the 10 MB limit.")
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext or 'none'}'. Upload .txt, .md, or .pdf files."
        )

    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(part.strip() for part in pages if part.strip())
    else:
        text = raw_bytes.decode("utf-8", errors="replace").strip()

    if not text:
        raise ValueError(f"No readable text found inside '{filename}'.")
    return text


def chunk_text(
    text: str,
    *,
    chunk_size: int = 900,
    overlap: int = 150,
) -> list[str]:
    """Split text into overlapping word-boundary-safe chunks.

    Args:
        text: Raw document text.
        chunk_size: Target maximum characters per chunk.
        overlap: Approximate trailing character overlap carried to the next chunk.

    Returns:
        Ordered list of non-empty chunk strings.
    """
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    total = len(cleaned)
    step_back = max(0, min(overlap, chunk_size // 3))

    while start < total:
        end = min(total, start + chunk_size)
        if end < total:
            split_at = cleaned.rfind(" ", start, end)
            if split_at > start + (chunk_size // 3):
                end = split_at
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= total:
            break
        next_start = max(start + 1, end - step_back)
        if next_start < end:
            space_after = cleaned.find(" ", next_start, end)
            if space_after != -1:
                next_start = space_after + 1
        start = next_start
    return chunks


def next_upload_source_id(existing_chunks: list[WorkspaceDocumentChunk]) -> str:
    """Return the next monotonic `DOC-NNN` citation ID (starting at `DOC-101`)."""
    highest = 100
    for chunk in existing_chunks:
        match = _DOC_ID_RE.match(chunk.source_id.strip())
        if match:
            highest = max(highest, int(match.group(1)))
    return f"DOC-{highest + 1}"


def ingest_document(
    retriever: HybridRetriever,
    *,
    title: str,
    text: str,
    filename: str = "",
    semantic_cache: SemanticCache | None = None,
    chunk_size: int = 900,
    overlap: int = 150,
) -> tuple[str, list[WorkspaceDocumentChunk]]:
    """Chunk, embed, upsert into ChromaDB, refresh BM25, and invalidate stale cache.

    Args:
        retriever: Active `HybridRetriever` wrapping ChromaDB + FastEmbed + BM25.
        title: Human-readable document title.
        text: Extracted or pasted document body text.
        filename: Optional original filename for metadata display.
        semantic_cache: Optional `SemanticCache` cleared on new ingestion.
        chunk_size: Max characters per chunk.
        overlap: Trailing character overlap between consecutive chunks.

    Returns:
        Tuple `(source_id, created_chunks)`.

    Raises:
        ValueError: If `title` or `text` is blank.
    """
    clean_title = title.strip()
    if not clean_title:
        raise ValueError("Document title must not be empty.")
    pieces = chunk_text(text, chunk_size=chunk_size, overlap=overlap)
    if not pieces:
        raise ValueError("Document contains no indexable text.")

    source_id = next_upload_source_id(retriever.list_documents())
    timestamp = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    chunks = [
        WorkspaceDocumentChunk(
            chunk_id=f"upload:{source_id}:c{idx:03d}",
            source_type="upload",
            source_id=source_id,
            title=clean_title,
            text=f"[{source_id}] {clean_title} (Part {idx + 1}/{len(pieces)})\n{piece}",
            url="",
            metadata={
                "filename": filename or clean_title,
                "part": idx + 1,
                "total_parts": len(pieces),
                "uploaded_at": timestamp,
            },
        )
        for idx, piece in enumerate(pieces)
    ]
    retriever.ingest_chunks(chunks)
    if semantic_cache is not None:
        semantic_cache.clear()
    return source_id, chunks
