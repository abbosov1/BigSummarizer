"""Local embedding backends for semantic search, RAG, and evaluation."""

from ai.embeddings.embedder import (
    BaseEmbedder,
    HashEmbedder,
    SentenceTransformerEmbedder,
)

__all__ = ["BaseEmbedder", "HashEmbedder", "SentenceTransformerEmbedder"]
