"""Embedding service protocol and local ONNX FastEmbed provider."""

from typing import Protocol


class EmbeddingService(Protocol):
    """Structural interface for dense text embedding providers."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of document texts into float vectors.

        Args:
            texts: Raw document strings to embed.

        Returns:
            List of float embedding vectors aligned with `texts`.
        """
        ...

    def embed_query(self, text: str) -> list[float]:
        """Embed a single user search query into a float vector.

        Args:
            text: Search query string.

        Returns:
            Float embedding vector.
        """
        ...


class FastEmbedProvider:
    """Lazy-loading local CPU ONNX embedding provider backed by FastEmbed.

    Default model `BAAI/bge-small-en-v1.5` produces 384-dimensional normalized
    vectors inside ~150 MB RAM with zero external API calls.
    """

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5") -> None:
        """Initialize provider configuration without loading model weights yet.

        Args:
            model_name: Hugging Face / FastEmbed identifier for the embedding model.
        """
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        """Lazily instantiate the underlying `fastembed.TextEmbedding` runtime."""
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple documents via FastEmbed ONNX runtime.

        Args:
            texts: Document strings to embed.

        Returns:
            List of float vectors matching input order; empty if `texts` is empty.
        """
        if not texts:
            return []
        model = self._get_model()
        return [vector.tolist() for vector in model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        """Embed a single query string via FastEmbed ONNX runtime.

        Args:
            text: User query string.

        Returns:
            Single float embedding vector.
        """
        model = self._get_model()
        if hasattr(model, "query_embed"):
            return next(iter(model.query_embed([text]))).tolist()
        return next(iter(model.embed([text]))).tolist()
