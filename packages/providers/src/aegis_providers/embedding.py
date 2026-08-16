"""OpenAI Embedding Provider with deterministic offline mock mode."""

import hashlib
import logging
import math
import os
import random
from collections.abc import Sequence

from aegis_providers.interfaces import EmbeddingProvider

logger = logging.getLogger(__name__)


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """OpenAI vector embedding provider supporting text-embedding-3-small and mock mode."""

    def __init__(
        self,
        api_key: str | None = None,
        model_name: str = "text-embedding-3-small",
        dimension: int = 1536,
        mock_mode: bool = False,
    ) -> None:
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self._model_name = model_name
        self._dimension = dimension
        self.mock_mode = mock_mode or not bool(self.api_key)

    @property
    def dimension(self) -> int:
        """Vector dimension."""
        return self._dimension

    @property
    def model_name(self) -> str:
        """Embedding model identifier."""
        return self._model_name

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Compute embeddings for a sequence of texts."""
        if not texts:
            return []

        if self.mock_mode:
            return [self._mock_embed_single(t) for t in texts]

        import openai

        client = openai.AsyncOpenAI(api_key=self.api_key)
        try:
            response = await client.embeddings.create(
                input=list(texts),
                model=self._model_name,
            )
            return [item.embedding for item in response.data]
        except Exception as ex:
            logger.warning(
                f"OpenAI embedding API call failed: {ex}. Falling back to deterministic embeddings."
            )
            return [self._mock_embed_single(t) for t in texts]

    def _mock_embed_single(self, text: str) -> list[float]:
        """Deterministic unit vector generation from input text."""
        # Derive integer seed from SHA-256 hash of text
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        seed = int.from_bytes(digest[:8], byteorder="big")
        rng = random.Random(seed)

        # Generate gaussian random numbers
        raw = [rng.gauss(0.0, 1.0) for _ in range(self._dimension)]
        # Normalize to unit length (L2 norm = 1.0)
        norm = math.sqrt(sum(x * x for x in raw))
        if norm > 0:
            return [x / norm for x in raw]
        return [1.0 / math.sqrt(self._dimension)] * self._dimension
