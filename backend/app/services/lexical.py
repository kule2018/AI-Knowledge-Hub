import math
from collections import Counter

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Chunk
from app.services.embeddings import tokenize


class InMemoryBM25:
    """内置 BM25，零依赖；生产可切换 Elasticsearch。"""

    def __init__(self, k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.docs: dict[int, list[str]] = {}
        self.df: Counter[str] = Counter()
        self.avgdl = 0.0

    def rebuild(self, db: Session) -> None:
        rows = db.query(Chunk.id, Chunk.content).all()
        self.docs = {row.id: tokenize(row.content) for row in rows}
        self._refresh_stats()

    def _refresh_stats(self) -> None:
        self.df = Counter()
        for tokens in self.docs.values():
            self.df.update(set(tokens))
        self.avgdl = (
            sum(len(t) for t in self.docs.values()) / len(self.docs) if self.docs else 0.0
        )

    def add(self, chunk_id: int, content: str) -> None:
        tokens = tokenize(content)
        old = self.docs.get(chunk_id)
        if old:
            for token in set(old):
                self.df[token] -= 1
        self.docs[chunk_id] = tokens
        self.df.update(set(tokens))
        self.avgdl = (
            sum(len(t) for t in self.docs.values()) / len(self.docs) if self.docs else 0.0
        )

    def delete(self, chunk_ids: list[int]) -> None:
        for chunk_id in chunk_ids:
            old = self.docs.pop(chunk_id, None)
            if old:
                for token in set(old):
                    self.df[token] -= 1
        self.avgdl = (
            sum(len(t) for t in self.docs.values()) / len(self.docs) if self.docs else 0.0
        )

    def search(self, query: str, top_k: int = 20) -> list[tuple[int, float]]:
        terms = [t for t in tokenize(query) if self.df.get(t, 0) > 0]
        if not terms or not self.docs:
            return []
        n = len(self.docs)
        scores: list[tuple[int, float]] = []
        for chunk_id, tokens in self.docs.items():
            tf = Counter(tokens)
            length = len(tokens) or 1
            score = 0.0
            for term in set(terms):
                freq = tf.get(term, 0)
                if not freq:
                    continue
                idf = math.log(1 + (n - self.df[term] + 0.5) / (self.df[term] + 0.5))
                score += idf * freq * (self.k1 + 1) / (
                    freq + self.k1 * (1 - self.b + self.b * length / (self.avgdl or 1))
                )
            if score > 0:
                scores.append((chunk_id, score))
        scores.sort(key=lambda item: item[1], reverse=True)
        return scores[:top_k]


class ElasticsearchBM25:
    def __init__(self) -> None:
        from elasticsearch import Elasticsearch

        self.client = Elasticsearch(settings.ELASTICSEARCH_URL)
        self.index = "knowledge_chunks"

    def rebuild(self, db: Session) -> None:
        if not self.client.indices.exists(index=self.index):
            self.client.indices.create(
                index=self.index,
                body={"mappings": {"properties": {"content": {"type": "text"}}}},
            )
        for chunk_id, content in db.query(Chunk.id, Chunk.content).all():
            self.client.index(
                index=self.index,
                id=str(chunk_id),
                document={"chunk_id": chunk_id, "content": content},
            )

    def add(self, chunk_id: int, content: str) -> None:
        self.client.index(
            index=self.index, id=str(chunk_id), document={"chunk_id": chunk_id, "content": content}
        )

    def delete(self, chunk_ids: list[int]) -> None:
        for chunk_id in chunk_ids:
            self.client.delete(index=self.index, id=str(chunk_id), ignore=404)

    def search(self, query: str, top_k: int = 20) -> list[tuple[int, float]]:
        response = self.client.search(
            index=self.index,
            body={"query": {"match": {"content": query}}, "size": top_k},
        )
        return [
            (int(hit["_id"]), float(hit["_score"]))
            for hit in response["hits"]["hits"]
        ]


_local_bm25 = InMemoryBM25()


def get_lexical(db: Session | None = None):
    if settings.ELASTICSEARCH_URL:
        try:
            return ElasticsearchBM25()
        except Exception:
            pass
    if db is not None and not _local_bm25.docs:
        _local_bm25.rebuild(db)
    return _local_bm25
