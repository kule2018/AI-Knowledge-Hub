import hashlib
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import QueryCache


def question_hash(question: str, base_id: int | None = None) -> str:
    return hashlib.sha256(f"{base_id or 0}:{question.strip().lower()}".encode()).hexdigest()


def get_cached(db: Session, question: str, base_id: int | None = None) -> dict | None:
    row = (
        db.query(QueryCache)
        .filter(
            QueryCache.question_hash == question_hash(question, base_id),
            (QueryCache.expires_at.is_(None)) | (QueryCache.expires_at > datetime.utcnow()),
        )
        .first()
    )
    if not row:
        return None
    row.hits = (row.hits or 0) + 1
    db.commit()
    return {"answer": row.answer, "sources": row.sources or [], "cached": True, "hits": row.hits}


def set_cached(db: Session, question: str, answer: str, sources: list,
               base_id: int | None = None, ttl_minutes: int = 60) -> QueryCache:
    digest = question_hash(question, base_id)
    row = db.query(QueryCache).filter(QueryCache.question_hash == digest).first()
    if not row:
        row = QueryCache(question_hash=digest, question=question)
        db.add(row)
    row.answer = answer
    row.sources = sources
    row.expires_at = datetime.utcnow() + timedelta(minutes=ttl_minutes)
    db.commit()
    db.refresh(row)
    return row
