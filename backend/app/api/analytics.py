from collections import defaultdict
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Document, Feedback, QueryLog, Ticket, User,
)
from app.schemas.business import QueryLogOut
from app.services.analytics import daily_queries, feedback_distribution, overview, top_questions
from app.services.acl import visible_base_ids
from app.services.enterprise import ws_id

router = APIRouter(prefix="/analytics", tags=["运营分析"])


@router.get("/overview")
def analytics_overview(
    days: int = 7,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return overview(db, days)


@router.get("/top-questions")
def questions(
    limit: int = 10,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return top_questions(db, limit)


@router.get("/daily")
def daily(
    days: int = 7,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return daily_queries(db, days)


@router.get("/feedback-distribution")
def distribution(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return feedback_distribution(db)


@router.get("/queries", response_model=list[QueryLogOut])
def queries(
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(QueryLog)
    if user.role != "admin":
        visible = visible_base_ids(db, user)
        query = query.filter(
            (QueryLog.user_id == user.id) | (QueryLog.base_id.in_(visible))
        )
    return query.order_by(QueryLog.id.desc()).limit(limit).all()


@router.get("/knowledge-gaps")
def knowledge_gaps(
    days: int = 30,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    visible = visible_base_ids(db, user)
    since = datetime.utcnow() - timedelta(days=days)
    missing = (
        db.query(QueryLog)
        .filter(QueryLog.created_at >= since, QueryLog.source_count == 0)
        .all()
    )
    if visible:
        missing = [row for row in missing if row.base_id is None or row.base_id in visible]
    low_rated = (
        db.query(Feedback)
        .filter(Feedback.created_at >= since, Feedback.rating <= 2)
        .all()
    )
    grouped: dict[str, dict] = {}
    for row in missing:
        key = row.question.strip()[:80] or "未命中问题"
        item = grouped.setdefault(key, {
            "question": key, "type": "no_source", "count": 0,
            "avg_rating": None, "sample": row.question, "base_id": row.base_id,
        })
        item["count"] += 1
    for row in low_rated:
        key = row.question.strip()[:80] or "低分问题"
        item = grouped.setdefault(key, {
            "question": key, "type": "low_rating", "count": 0,
            "avg_rating": 0, "sample": row.question, "base_id": None,
        })
        item["count"] += 1
        if row.rating is not None:
            item["avg_rating"] = (
                (item["avg_rating"] * (item["count"] - 1) + row.rating) / item["count"]
            )
    return sorted(grouped.values(), key=lambda x: x["count"], reverse=True)[:50]


@router.post("/knowledge-gaps/ticket")
def gap_to_ticket(
    question: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = Ticket(
        code=f"TK-{db.query(Ticket).count() + 1:05d}",
        workspace_id=ws_id(user),
        title=f"知识缺口：{question[:60]}",
        type="knowledge_gap",
        priority="high",
        status="open",
        source="gap_analysis",
        user_id=user.id,
        description=f"以下问题缺少可信知识支撑，请补充或修正文档：\n\n{question}",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return {"id": ticket.id, "code": ticket.code, "title": ticket.title}


@router.get("/document-health")
def document_health(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    visible = visible_base_ids(db, user)
    docs = db.query(Document).filter(Document.base_id.in_(visible)).all()
    now = datetime.utcnow()
    feedback_scores: dict[int, list[int]] = defaultdict(list)
    for row in db.query(Feedback).all():
        log = db.query(QueryLog).filter(QueryLog.id == row.query_log_id).first()
        if log and log.answer_preview:
            for doc in docs:
                if doc.name in log.answer_preview:
                    feedback_scores[doc.id].append(row.rating or 0)
    result = []
    for doc in docs:
        score = 100
        reasons = []
        if doc.lifecycle_status == "archived":
            score -= 40
            reasons.append("已归档")
        if doc.expires_at and doc.expires_at <= now:
            score -= 25
            reasons.append("已过期")
        if not doc.owner_id:
            score -= 15
            reasons.append("无责任人")
        if not doc.last_accessed_at or (now - doc.last_accessed_at).days > 90:
            score -= 15
            reasons.append("长期未访问")
        ratings = feedback_scores.get(doc.id, [])
        if ratings and sum(ratings) / len(ratings) < 3:
            score -= 20
            reasons.append("引用评分偏低")
        score = max(0, score)
        result.append({
            "id": doc.id, "name": doc.name, "base_id": doc.base_id,
            "score": score, "level": "healthy" if score >= 80 else "warning" if score >= 50 else "risk",
            "reasons": reasons,
            "owner_id": doc.owner_id,
            "last_accessed_at": doc.last_accessed_at,
        })
    return sorted(result, key=lambda x: x["score"])
