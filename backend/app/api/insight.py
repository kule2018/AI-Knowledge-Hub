import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Conversation, Document, Feedback, Favorite, QueryLog, Ticket, UsageRecord, User,
)
from app.schemas.p2 import ChatBiIn, ChatBiOut
from app.services.acl import visible_base_ids
from app.services.enterprise import ws_id

router = APIRouter(prefix="/insight", tags=["数据洞察与工作台"])


@router.post("/chatbi", response_model=ChatBiOut)
def chatbi(
    payload: ChatBiIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    question = payload.question
    visible = visible_base_ids(db, user)
    since = datetime.utcnow() - timedelta(days=30)
    queries = db.query(QueryLog).filter(QueryLog.created_at >= since).all()
    if visible:
        queries = [q for q in queries if q.base_id is None or q.base_id in visible]
    feedbacks = db.query(Feedback).filter(Feedback.created_at >= since).all()
    usage = db.query(UsageRecord).filter(UsageRecord.created_at >= since).all()
    tickets = db.query(Ticket).filter(Ticket.created_at >= since).all()

    if "满意" in question or "评分" in question or "反馈" in question:
        avg = sum(f.rating for f in feedbacks if f.rating) / max(1, len([f for f in feedbacks if f.rating]))
        data = {"feedback_count": len(feedbacks), "avg_rating": round(avg, 2)}
        chart = [
            {"label": f"{star}星", "value": len([f for f in feedbacks if f.rating == star])}
            for star in range(1, 6)
        ]
        return ChatBiOut(answer=(
            f"近 30 天共收到 {len(feedbacks)} 条反馈，平均评分 {avg:.2f}。"
            f"其中 {chart[0]['value'] + chart[1]['value']} 条为低分反馈，建议结合知识运营页排查。"
        ), data=data, chart=chart)

    if "成本" in question or "token" in question.lower() or "费用" in question:
        cost = sum(r.cost or 0 for r in usage)
        tokens = sum((r.tokens_in or 0) + (r.tokens_out or 0) for r in usage)
        data = {"cost": round(cost, 6), "tokens": tokens, "requests": len(usage)}
        return ChatBiOut(answer=(
            f"近 30 天共记录 {len(usage)} 次用量，消耗 {tokens} Tokens，估算成本 {cost:.6f} USD。"
        ), data=data, chart=[{"label": "成本", "value": round(cost, 6)}])

    if "工单" in question:
        open_count = len([t for t in tickets if t.status in ("open", "processing")])
        resolved = len([t for t in tickets if t.status in ("resolved", "closed")])
        data = {"open": open_count, "resolved": resolved}
        return ChatBiOut(answer=(
            f"近 30 天新建 {len(tickets)} 个工单，其中待处理 {open_count} 个，已解决 {resolved} 个。"
        ), data=data, chart=[
            {"label": "待处理", "value": open_count}, {"label": "已解决", "value": resolved},
        ])

    by_day: dict[str, int] = {}
    for row in queries:
        day = row.created_at.strftime("%m-%d") if row.created_at else "未知"
        by_day[day] = by_day.get(day, 0) + 1
    chart = [{"label": day, "value": count} for day, count in sorted(by_day.items())][-14:]
    avg_latency = sum(q.latency_ms for q in queries) / max(1, len(queries))
    empty = len([q for q in queries if q.source_count == 0])
    data = {
        "queries": len(queries), "avg_latency_ms": round(avg_latency),
        "no_source": empty, "conversations": db.query(Conversation).filter(Conversation.user_id == user.id).count(),
    }
    return ChatBiOut(answer=(
        f"近 30 天共 {len(queries)} 次问答，平均响应 {avg_latency:.0f}ms，"
        f"其中 {empty} 次未命中知识，无命中率 {empty / max(1, len(queries)) * 100:.1f}%。"
    ), data=data, chart=chart)


@router.get("/home")
def home(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    visible = visible_base_ids(db, user)
    favorites = (
        db.query(Favorite)
        .filter(Favorite.user_id == user.id)
        .order_by(Favorite.id.desc())
        .limit(10)
        .all()
    )
    recent = (
        db.query(Document)
        .filter(Document.base_id.in_(visible), Document.status == "indexed")
        .order_by(Document.updated_at.desc())
        .limit(10)
        .all()
    )
    docs = (
        db.query(Document)
        .filter(Document.base_id.in_(visible))
        .all()
    )
    recommended = sorted(
        docs,
        key=lambda d: (
            (d.owner_id == user.id) * 2
            + (d.last_accessed_at is None) * 1
            + (d.updated_at.timestamp() if d.updated_at else 0) / 1e9
        ),
        reverse=True,
    )[:10]
    drafts = (
        db.query(Document)
        .filter(Document.base_id.in_(visible), Document.review_status.in_(["pending", "in_approval"]))
        .order_by(Document.submitted_at.desc())
        .limit(5)
        .all()
    )
    return {
        "favorites": [
            {"id": f.id, "title": f.title, "doc_id": f.doc_id, "chunk_id": f.chunk_id}
            for f in favorites
        ],
        "recent": [
            {"id": d.id, "name": d.name, "base_id": d.base_id, "updated_at": d.updated_at, "version": d.version}
            for d in recent
        ],
        "recommended": [
            {"id": d.id, "name": d.name, "base_id": d.base_id, "reason": "我负责的" if d.owner_id == user.id else "待复核"}
            for d in recommended
        ],
        "drafts": [
            {"id": d.id, "name": d.name, "review_status": d.review_status}
            for d in drafts
        ],
        "stats": {
            "queries": db.query(QueryLog).filter(QueryLog.user_id == user.id).count(),
            "conversations": db.query(Conversation).filter(Conversation.user_id == user.id).count(),
            "visible_docs": len(docs),
        },
    }
