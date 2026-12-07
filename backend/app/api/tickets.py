from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Feedback,
    QueryLog,
    Ticket,
    TicketComment,
    User,
)
from app.schemas.business import (
    FeedbackIn,
    FeedbackOut,
    TicketCommentIn,
    TicketCommentOut,
    TicketCreateIn,
    TicketOut,
    TicketUpdateIn,
)
from app.services.audit import log
from app.services.notification import notify_users

router = APIRouter(prefix="/tickets", tags=["工单与反馈"])


def _code(db: Session) -> str:
    return f"TK-{db.query(Ticket).count() + 1:05d}"


@router.get("/feedbacks", response_model=list[FeedbackOut])
def list_feedbacks(
    limit: int = 100,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(Feedback).order_by(Feedback.id.desc()).limit(limit).all()


@router.post("/feedbacks", response_model=FeedbackOut, status_code=201)
def create_feedback(
    payload: FeedbackIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query_log = (
        db.query(QueryLog).filter(QueryLog.trace_id == payload.trace_id).first()
        if payload.trace_id
        else None
    )
    feedback = Feedback(
        user_id=user.id,
        query_log_id=query_log.id if query_log else None,
        trace_id=payload.trace_id,
        question=payload.question,
        rating=payload.rating,
        reason=payload.reason,
        correct_answer=payload.correct_answer,
    )
    db.add(feedback)
    db.flush()

    if payload.create_ticket:
        base_id = payload.base_id or (query_log.base_id if query_log else None)
        ticket = Ticket(
            code=_code(db),
            title=f"问答纠错：{payload.question[:40]}",
            type="纠错",
            priority="high" if payload.rating <= 2 else "normal",
            source="feedback",
            user_id=user.id,
            base_id=base_id,
            query_log_id=query_log.id if query_log else None,
            feedback_id=feedback.id,
            description=(
                f"用户评分：{payload.rating}/5\n"
                f"问题描述：{payload.reason or '未填写'}\n"
                f"期望答案：{payload.correct_answer or '未填写'}"
            ),
            due_at=datetime.utcnow() + timedelta(hours=24 if payload.rating <= 2 else 72),
        )
        db.add(ticket)
        db.flush()
        admin_ids = [row.id for row in db.query(User).filter(User.role == "admin").all()]
        notify_users(
            db, admin_ids, "ticket", "新的纠错工单",
            f"{ticket.code} {ticket.title}", link="/tickets",
        )
        log(db, "create_ticket_from_feedback", user.id, "ticket", str(ticket.id))
    db.commit()
    db.refresh(feedback)
    return feedback


@router.get("", response_model=list[TicketOut])
def list_tickets(
    status: str | None = None,
    type: str | None = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Ticket)
    if status:
        query = query.filter(Ticket.status == status)
    if type:
        query = query.filter(Ticket.type == type)
    return query.order_by(Ticket.id.desc()).limit(limit).all()


@router.post("", response_model=TicketOut, status_code=201)
def create_ticket(
    payload: TicketCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = Ticket(
        code=_code(db),
        title=payload.title,
        type=payload.type,
        priority=payload.priority,
        source="manual",
        user_id=user.id,
        base_id=payload.base_id,
        doc_id=payload.doc_id,
        description=payload.description,
        due_at=datetime.utcnow() + timedelta(hours=72),
    )
    db.add(ticket)
    db.flush()
    log(db, "create_ticket", user.id, "ticket", str(ticket.id))
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    return ticket


@router.patch("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    for field in ("status", "priority", "assignee_id", "resolution", "due_at"):
        value = getattr(payload, field)
        if value is not None:
            setattr(ticket, field, value)
    if payload.status == "resolved" and user.id:
        notify_users(
            db, [ticket.user_id], "ticket", "工单已解决",
            f"{ticket.code} {ticket.title}", link="/tickets",
        )
    log(db, "update_ticket", user.id, "ticket", str(ticket_id), {"status": ticket.status})
    db.commit()
    db.refresh(ticket)
    return ticket


@router.get("/{ticket_id}/comments", response_model=list[TicketCommentOut])
def list_comments(
    ticket_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        db.query(TicketComment)
        .filter(TicketComment.ticket_id == ticket_id)
        .order_by(TicketComment.id)
        .all()
    )


@router.post("/{ticket_id}/comments", response_model=TicketCommentOut, status_code=201)
def add_comment(
    ticket_id: int,
    payload: TicketCommentIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.query(Ticket).filter(Ticket.id == ticket_id).first():
        raise HTTPException(status_code=404, detail="工单不存在")
    comment = TicketComment(ticket_id=ticket_id, user_id=user.id, content=payload.content)
    db.add(comment)
    db.flush()
    log(db, "comment_ticket", user.id, "ticket", str(ticket_id))
    db.commit()
    db.refresh(comment)
    return comment
