import hashlib
import math
import re
from typing import Protocol

import httpx

from app.core.config import Settings, get_settings

_TOKEN_RE = re.compile(r"[a-zçğıöşü0-9]+")
_STOPWORDS = frozenset(
    "ve ile bir bu da de için olan olarak gibi çok daha en the and of in for with to a".split()
)


class EmbeddingProvider(Protocol):
    async def embed(self, text: str) -> list[float]: ...


def _tokenize(text: str) -> list[str]:
    lowered = text.replace("İ", "i").replace("I", "ı").lower()
    return [t for t in _TOKEN_RE.findall(lowered) if t not in _STOPWORDS and len(t) > 1]


class HashingEmbedder:
    """Feature-hashed bag of unigrams and bigrams, L2-normalised.

    Keeps matching fully deterministic and offline; cosine similarity on these vectors
    behaves like a sublinear-TF lexical overlap score.
    """

    def __init__(self, dim: int) -> None:
        self.dim = dim

    async def embed(self, text: str) -> list[float]:
        return self.embed_sync(text)

    def embed_sync(self, text: str) -> list[float]:
        tokens = _tokenize(text)
        # Turkish is agglutinative, so a 5-char prefix works as a cheap stemmer.
        stems = [t[:5] for t in tokens]
        features = stems + [f"{a}_{b}" for a, b in zip(stems, stems[1:], strict=False)]

        counts: dict[int, float] = {}
        for feature in features:
            digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] & 1 else -1.0
            counts[index] = counts.get(index, 0.0) + sign

        vector = [0.0] * self.dim
        for index, value in counts.items():
            vector[index] = math.copysign(1.0 + math.log(abs(value)), value) if value else 0.0
        norm = math.sqrt(sum(v * v for v in vector))
        return [v / norm for v in vector] if norm else vector


class OpenAIEmbedder:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self._settings = settings
        self._client = client

    async def embed(self, text: str) -> list[float]:
        payload = {
            "model": self._settings.openai_embedding_model,
            "input": text,
            "dimensions": self._settings.embedding_dim,
        }
        headers = {"Authorization": f"Bearer {self._settings.openai_api_key}"}
        client = self._client or httpx.AsyncClient(timeout=self._settings.ai_timeout_seconds)
        try:
            response = await client.post(
                "https://api.openai.com/v1/embeddings", json=payload, headers=headers
            )
            response.raise_for_status()
            return response.json()["data"][0]["embedding"]
        finally:
            if self._client is None:
                await client.aclose()


def get_embedder() -> EmbeddingProvider:
    settings = get_settings()
    if settings.mock_ai or not settings.openai_api_key:
        return HashingEmbedder(settings.embedding_dim)
    return OpenAIEmbedder(settings)
