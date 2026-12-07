from datetime import datetime, timedelta

from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.db.models import Document, Feedback, KnowledgeBase, QueryLog, Ticket


def overview(db: Session, days: int = 7) -> dict:
    since = datetime.utcnow() - timedelta(days=days)
    queries = db.query(QueryLog).filter(QueryLog.created_at >= since).all()
    feedbacks = db.query(Feedback).filter(Feedback.created_at >= since).all()
    return {
        "query_count": len(queries),
        "avg_latency_ms": int(sum(q.latency_ms or 0 for q in queries) / len(queries)) if queries else 0,
        "feedback_count": len(feedbacks),
        "avg_rating": round(sum(f.rating or 0 for f in feedbacks) / len(feedbacks), 2) if feedbacks else 0,
        "open_tickets": db.query(Ticket).filter(Ticket.status.in_(["open", "processing"])).count(),
        "resolved_tickets": db.query(Ticket).filter(Ticket.status.in_(["resolved", "closed"])).count(),
        "base_count": db.query(KnowledgeBase).count(),
        "indexed_docs": db.query(Document).filter(Document.status == "indexed").count(),
    }


def top_questions(db: Session, limit: int = 10) -> list[dict]:
    rows = (
        db.query(QueryLog.question, func.count(QueryLog.id).label("count"))
        .group_by(QueryLog.question)
        .order_by(desc("count"))
        .limit(limit)
        .all()
    )
    return [{"question": row.question, "count": row.count} for row in rows]


def daily_queries(db: Session, days: int = 7) -> list[dict]:
    since = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(func.date(QueryLog.created_at).label("day"), func.count(QueryLog.id).label("count"))
        .filter(QueryLog.created_at >= since)
        .group_by(func.date(QueryLog.created_at))
        .order_by("day")
        .all()
    )
    return [{"day": str(row.day), "count": row.count} for row in rows]


def feedback_distribution(db: Session) -> list[dict]:
    rows = (
        db.query(Feedback.rating, func.count(Feedback.id).label("count"))
        .group_by(Feedback.rating)
        .order_by(Feedback.rating)
        .all()
    )
    return [{"rating": row.rating, "count": row.count} for row in rows]
