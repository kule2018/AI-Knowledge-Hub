import json
import math
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Chunk, vector_to_list
from app.db.session import SessionLocal


class InMemoryVectorStore:
    def __init__(self) -> None:
        self.vectors: dict[int, list[float]] = {}
        self.meta: dict[int, int] = {}

    def rebuild(self, db: Session) -> None:
        self.vectors.clear()
        self.meta.clear()
        for chunk_id, base_id, embedding in db.query(
            Chunk.id, Chunk.base_id, Chunk.embedding
        ).all():
            vector = vector_to_list(embedding)
            if vector:
                self.vectors[chunk_id] = vector
                self.meta[chunk_id] = base_id

    def add(self, chunk_id: int, vector: list[float], base_id: int) -> None:
        self.vectors[chunk_id] = vector
        self.meta[chunk_id] = base_id

    def delete(self, chunk_ids: list[int]) -> None:
        for chunk_id in chunk_ids:
            self.vectors.pop(chunk_id, None)
            self.meta.pop(chunk_id, None)

    def search(
        self, query_vector: list[float], top_k: int = 20, base_id: int | None = None
    ) -> list[tuple[int, float]]:
        scores: list[tuple[int, float]] = []
        for chunk_id, vector in self.vectors.items():
            if base_id is not None and self.meta.get(chunk_id) != base_id:
                continue
            score = sum(a * b for a, b in zip(query_vector, vector)) / (
                (math.sqrt(sum(a * a for a in query_vector)) or 1.0)
                * (math.sqrt(sum(b * b for b in vector)) or 1.0)
            )
            scores.append((chunk_id, score))
        scores.sort(key=lambda item: item[1], reverse=True)
        return scores[:top_k]


class PgVectorStore:
    def rebuild(self, db: Session | None = None) -> None:
        with SessionLocal() as session:
            session.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            session.commit()

    def add(self, chunk_id: int, vector: list[float], base_id: int) -> None:
        with SessionLocal() as session:
            session.execute(
                text("UPDATE chunks SET embedding = CAST(:vec AS vector) WHERE id = :cid"),
                {"vec": json.dumps(vector), "cid": chunk_id},
            )
            session.commit()

    def delete(self, chunk_ids: list[int]) -> None:
        with SessionLocal() as session:
            for chunk_id in chunk_ids:
                session.execute(text("DELETE FROM chunks WHERE id = :cid"), {"cid": chunk_id})
            session.commit()

    def search(
        self, query_vector: list[float], top_k: int = 20, base_id: int | None = None
    ) -> list[tuple[int, float]]:
        sql = "SELECT id, 1 - (embedding <=> CAST(:vec AS vector)) AS score FROM chunks"
        params: dict[str, Any] = {"vec": json.dumps(query_vector), "k": top_k}
        if base_id is not None:
            sql += " WHERE base_id = :base_id"
            params["base_id"] = base_id
        sql += " ORDER BY embedding <=> CAST(:vec AS vector) LIMIT :k"
        with SessionLocal() as session:
            rows = session.execute(text(sql), params).all()
        return [(int(row.id), float(row.score)) for row in rows]


class MilvusVectorStore:
    def __init__(self) -> None:
        from pymilvus import Collection, CollectionSchema, DataType, FieldSchema, connections

        connections.connect(uri=settings.MILVUS_URI)
        fields = [
            FieldSchema(name="id", dtype=DataType.INT64, is_primary=True),
            FieldSchema(name="base_id", dtype=DataType.INT64),
            FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=settings.EMBEDDING_DIM),
        ]
        schema = CollectionSchema(fields)
        self.collection = Collection(settings.MILVUS_COLLECTION, schema)
        self.collection.create_index(
            "vector", {"index_type": "IVF_FLAT", "metric_type": "COSINE", "params": {"nlist": 128}}
        )
        self.collection.load()

    def rebuild(self, db: Session | None = None) -> None:
        self.collection.drop()
        raise RuntimeError("需在重建后重新初始化 Milvus collection")

    def add(self, chunk_id: int, vector: list[float], base_id: int) -> None:
        self.collection.insert([[chunk_id], [base_id], [vector]])

    def delete(self, chunk_ids: list[int]) -> None:
        self.collection.delete(f"id in {chunk_ids}")

    def search(
        self, query_vector: list[float], top_k: int = 20, base_id: int | None = None
    ) -> list[tuple[int, float]]:
        expr = f"base_id == {base_id}" if base_id is not None else ""
        results = self.collection.search(
            [query_vector], "vector", {"metric_type": "COSINE", "params": {"nprobe": 10}},
            limit=top_k, expr=expr or None,
        )
        return [(int(hit.id), float(hit.distance)) for hit in results[0]]


_memory_store = InMemoryVectorStore()


def get_vector_store(db: Session | None = None):
    backend = settings.VECTOR_BACKEND.lower()
    if backend == "pgvector" and not settings.is_sqlite:
        return PgVectorStore()
    if backend == "milvus":
        try:
            return MilvusVectorStore()
        except Exception:
            pass
    if db is not None and not _memory_store.vectors:
        _memory_store.rebuild(db)
    return _memory_store
