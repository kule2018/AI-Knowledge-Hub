import time
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Conversation, ConversationMessage, QueryLog, User
from app.schemas.rag import (
    ConversationDetailOut, ConversationIn, ConversationOut, MessageIn, MessageOut,
)
from app.services.acl import can_access
from app.services.audit import log
from app.services.enterprise import dlp_check, record_usage, ws_id
from app.services.retrieval import RetrievalService

router = APIRouter(prefix="/chat", tags=["问答会话"])


def _get_conversation(db: Session, conversation_id: int, user: User) -> Conversation:
    conv = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conv or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conv


@router.get("/conversations", response_model=list[ConversationOut])
def conversations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(Conversation)
        .filter(Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(100)
        .all()
    )


@router.post("/conversations", response_model=ConversationOut, status_code=201)
def create_conversation(
    payload: ConversationIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.base_id and not can_access(db, user, payload.base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")
    conv = Conversation(
        workspace_id=ws_id(user),
        user_id=user.id,
        title=payload.title or "新对话",
        base_id=payload.base_id,
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = _get_conversation(db, conversation_id, user)
    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.id.asc())
        .all()
    )
    return ConversationDetailOut.model_validate({**conv.__dict__, "messages": messages})


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = _get_conversation(db, conversation_id, user)
    db.delete(conv)
    db.commit()
    log(db, "delete_conversation", user.id, "conversation", str(conversation_id))


@router.post("/conversations/{conversation_id}/messages", response_model=MessageOut)
def send_message(
    conversation_id: int,
    payload: MessageIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    conv = _get_conversation(db, conversation_id, user)
    base_id = conv.base_id
    if base_id and not can_access(db, user, base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")

    workspace_id = ws_id(user)
    question, blocked = dlp_check(db, workspace_id, payload.question)
    if blocked:
        raise HTTPException(status_code=400, detail="问题命中敏感内容拦截规则")

    recent = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conv.id)
        .order_by(ConversationMessage.id.desc())
        .limit(12)
        .all()
    )
    history: list[dict] = []
    pending_question = ""
    for msg in reversed(recent):
        if msg.role == "user":
            if pending_question:
                history.append({"question": pending_question, "answer": ""})
            pending_question = msg.content
        elif msg.role == "assistant" and pending_question:
            history.append({"question": pending_question, "answer": msg.content})
            pending_question = ""

    db.add(ConversationMessage(conversation_id=conv.id, role="user", content=payload.question))
    started = time.perf_counter()
    result = RetrievalService(db).query(
        question,
        base_id=base_id,
        top_k=payload.top_k,
        history=history,
    )
    answer, _ = dlp_check(db, workspace_id, result["answer"])
    result["answer"] = answer
    latency = int((time.perf_counter() - started) * 1000)

    assistant_msg = ConversationMessage(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        sources=result["sources"],
        pipeline=result["pipeline"],
        trace_id=result["trace_id"],
    )
    db.add(assistant_msg)
    db.add(
        QueryLog(
            user_id=user.id,
            base_id=base_id,
            question=payload.question,
            answer_preview=answer[:240],
            trace_id=result["trace_id"],
            latency_ms=latency,
            source_count=len(result["sources"]),
        )
    )
    conv.updated_at = datetime.utcnow()
    if conv.title == "新对话" and len(payload.question) > 0:
        conv.title = payload.question[:40]
    db.commit()
    db.refresh(assistant_msg)

    tokens_in = len(question) // 2 + sum(len(str(s.get("content", ""))) for s in result["sources"]) // 2
    record_usage(
        db, workspace_id, user.id, "/chat/messages", tokens_in, len(answer) // 2, latency,
        getattr(user, "api_key_id", None),
    )
    return assistant_msg
