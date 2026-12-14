"""Embedding backends (SentenceTransformers + deterministic lightweight fallback)."""

from __future__ import annotations

import hashlib
import math
import os
import re
from abc import ABC, abstractmethod
from typing import Any

_WORD_RE = re.compile(r"\w+", re.UNICODE)


class BaseEmbedder(ABC):
    """Abstract interface for text embedding models."""

    model_name: str
    dimension: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        """Return L2-normalized embedding vectors for each text."""


class HashEmbedder(BaseEmbedder):
    """Deterministic bag-of-words hashed embedding (384-d) for offline/fast unit tests."""

    def __init__(self, dimension: int = 384) -> None:
        self.model_name = f"hash-bow-{dimension}"
        self.dimension = dimension

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            vec = [0.0] * self.dimension
            for token in _WORD_RE.findall(text.lower()):
                digest = int(hashlib.blake2b(token.encode("utf-8"), digest_size=8).hexdigest(), 16)
                idx = digest % self.dimension
                sign = 1.0 if (digest >> 8) & 1 else -1.0
                vec[idx] += sign
            norm = math.sqrt(sum(v * v for v in vec)) or 1.0
            vectors.append([v / norm for v in vec])
        return vectors


class SentenceTransformerEmbedder(BaseEmbedder):
    """Open-weight Sentence Transformers embedder with offline cache support."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        device: str = "auto",
        offline: bool | None = None,
    ) -> None:
        self.model_name = model_name
        self.dimension = 384
        self._device = device
        if offline is None:
            offline = os.getenv("AI_OFFLINE_MODE", "false").lower() == "true"
        self._offline = offline
        self._model: Any = None

    def _load(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            from ai.inference.summarizer import detect_device

            device = detect_device(self._device)
            self._model = SentenceTransformer(
                self.model_name,
                device=device,
                local_files_only=self._offline,
            )
            dim = self._model.get_sentence_embedding_dimension()
            if dim:
                self.dimension = int(dim)
        return self._model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        model = self._load()
        arr = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [row.tolist() for row in arr]
