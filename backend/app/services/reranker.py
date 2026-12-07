from functools import lru_cache

import httpx

from app.core.config import settings
from app.services.embeddings import tokenize

Candidate = tuple[int, str, float]


class NoopReranker:
    """无外部模型时基于词项重合度做轻量重排。"""

    def rerank(self, query: str, candidates: list[Candidate]) -> list[tuple[int, float]]:
        query_tokens = set(tokenize(query))
        result: list[tuple[int, float]] = []
        for chunk_id, text, score in candidates:
            text_tokens = set(tokenize(text))
            overlap = len(query_tokens & text_tokens) / (len(query_tokens) or 1)
            result.append((chunk_id, min(1.0, score + overlap * 0.08)))
        result.sort(key=lambda item: item[1], reverse=True)
        return result


class LocalReranker:
    def __init__(self) -> None:
        from FlagEmbedding import FlagReranker

        self.model = FlagReranker(settings.RERANKER_MODEL, use_fp16=True)

    def rerank(self, query: str, candidates: list[Candidate]) -> list[tuple[int, float]]:
        if not candidates:
            return []
        scores = self.model.compute_score(
            [[query, text] for _, text, _ in candidates], normalize=True
        )
        if hasattr(scores, "tolist"):
            scores = scores.tolist()
        pairs = sorted(
            zip([cid for cid, _, _ in candidates], scores), key=lambda item: item[1], reverse=True
        )
        return [(int(cid), float(score)) for cid, score in pairs]


class ApiReranker:
    def rerank(self, query: str, candidates: list[Candidate]) -> list[tuple[int, float]]:
        if not candidates:
            return []
        response = httpx.post(
            f"{settings.RERANKER_API_BASE.rstrip('/')}/rerank",
            json={
                "model": settings.RERANKER_MODEL,
                "query": query,
                "documents": [text for _, text, _ in candidates],
            },
            headers={"Authorization": f"Bearer {settings.RERANKER_API_KEY}"},
            timeout=60,
        )
        response.raise_for_status()
        items = response.json().get("results", [])
        return [(candidates[item["index"]][0], float(item["relevance_score"])) for item in items]


@lru_cache
def get_reranker():
    provider = settings.RERANKER_PROVIDER.lower()
    if provider == "local":
        try:
            return LocalReranker()
        except ImportError:
            return NoopReranker()
    if provider == "api" and settings.RERANKER_API_BASE:
        return ApiReranker()
    return NoopReranker()
