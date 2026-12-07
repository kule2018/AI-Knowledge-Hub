import hashlib
import math
import re
from functools import lru_cache

import httpx

from app.core.config import settings


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z0-9_]+", text.lower())
    for segment in re.findall(r"[\u4e00-\u9fff]+", text):
        for i, char in enumerate(segment):
            tokens.append(char)
            if i + 1 < len(segment):
                tokens.append(segment[i : i + 2])
    return tokens


class DemoEmbedding:
    """离线可用的确定性哈希向量，用于演示检索链路（非语义模型）。"""

    def __init__(self, dim: int) -> None:
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(text) for text in texts]

    def _one(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        tokens = tokenize(text)
        for token in tokens:
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign * (1.0 + min(tokens.count(token), 3) * 0.15)
        norm = math.sqrt(sum(v * v for v in vector)) or 1.0
        return [round(v / norm, 6) for v in vector]


class LocalEmbedding:
    def __init__(self) -> None:
        from sentence_transformers import SentenceTransformer

        self.model = SentenceTransformer(settings.EMBEDDING_MODEL)
        self.dim = self.model.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = self.model.encode(
            texts, batch_size=32, normalize_embeddings=True, show_progress_bar=False
        )
        return [v.tolist() for v in vectors]


class ApiEmbedding:
    def __init__(self) -> None:
        self.base = settings.EMBEDDING_API_BASE.rstrip("/")
        self.headers = {"Authorization": f"Bearer {settings.EMBEDDING_API_KEY}"}

    def embed(self, texts: list[str]) -> list[list[float]]:
        response = httpx.post(
            f"{self.base}/embeddings",
            json={"model": settings.EMBEDDING_MODEL, "input": texts},
            headers=self.headers,
            timeout=60,
        )
        response.raise_for_status()
        return [item["embedding"] for item in response.json()["data"]]


@lru_cache
def get_embedder():
    provider = settings.EMBEDDING_PROVIDER.lower()
    if provider == "local":
        return LocalEmbedding()
    if provider == "api":
        return ApiEmbedding()
    return DemoEmbedding(settings.EMBEDDING_DIM)
