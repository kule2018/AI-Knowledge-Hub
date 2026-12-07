from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Document, KnowledgeBase, PublicPortal, Ticket, User,
)
from app.schemas.growth import PortalIn, TicketToKnowledgeIn
from app.services.acl import can_access, visible_base_ids
from app.services.enterprise import ws_id
from app.services.ingestion import create_document

router = APIRouter(prefix="/growth", tags=["增长与门户"])


@router.post("/tickets/{ticket_id}/to-knowledge", status_code=201)
def ticket_to_knowledge(
    ticket_id: int,
    payload: TicketToKnowledgeIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise HTTPException(status_code=404, detail="工单不存在")
    if payload.base_id and not can_access(db, user, payload.base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")
    content = (
        f"# {ticket.title}\n\n"
        f"## 问题\n{ticket.description or ticket.title}\n\n"
        f"## 解决方案\n{ticket.resolution or payload.answer}\n"
    )
    doc = create_document(db, payload.base_id, f"{ticket.title[:60]}.md", content.encode("utf-8"))
    doc.workspace_id = ws_id(user)
    doc.owner_id = user.id
    doc.review_status = "approved" if not payload.require_review else "pending"
    doc.status = "pending" if doc.review_status == "approved" else "pending_review"
    db.commit()
    return {"id": doc.id, "name": doc.name, "status": doc.status}


@router.get("/portals")
def portals(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(PublicPortal).filter(PublicPortal.workspace_id == ws_id(user)).all()
    return [
        {
            "id": r.id, "slug": r.slug, "name": r.name, "base_ids": r.base_ids,
            "domain": r.domain, "branding": r.branding, "enabled": r.enabled,
        }
        for r in rows
    ]


@router.post("/portals", status_code=201)
def create_portal(payload: PortalIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if db.query(PublicPortal).filter(PublicPortal.slug == payload.slug).first():
        raise HTTPException(status_code=400, detail="门户标识已存在")
    row = PublicPortal(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "slug": row.slug, "name": row.name}


@router.put("/portals/{portal_id}")
def update_portal(portal_id: int, payload: PortalIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(PublicPortal).filter(
        PublicPortal.id == portal_id, PublicPortal.workspace_id == ws_id(user)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="门户不存在")
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    db.commit()
    return {"message": "门户已更新"}


@router.delete("/portals/{portal_id}")
def delete_portal(portal_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(PublicPortal).filter(
        PublicPortal.id == portal_id, PublicPortal.workspace_id == ws_id(user)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="门户不存在")
    db.delete(row)
    db.commit()
    return {"message": "门户已删除"}


@router.get("/portal/{slug}")
def public_portal(slug: str, db: Session = Depends(get_db)):
    row = db.query(PublicPortal).filter(PublicPortal.slug == slug, PublicPortal.enabled.is_(True)).first()
    if not row:
        raise HTTPException(status_code=404, detail="门户不存在或未启用")
    bases = (
        db.query(KnowledgeBase)
        .filter(KnowledgeBase.id.in_(row.base_ids or []))
        .all()
    )
    return {
        "name": row.name,
        "branding": row.branding or {},
        "bases": [{"id": b.id, "name": b.name, "description": b.description} for b in bases],
    }


@router.get("/i18n/{locale}")
def translations(locale: str):
    dicts = {
        "zh": {
            "app.name": "Knowledge Hub", "nav.knowledge": "知识管理", "nav.chat": "智能问答",
            "action.save": "保存", "action.delete": "删除", "action.create": "创建",
        },
        "en": {
            "app.name": "Knowledge Hub", "nav.knowledge": "Knowledge", "nav.chat": "Chat",
            "action.save": "Save", "action.delete": "Delete", "action.create": "Create",
        },
    }
    return dicts.get(locale, dicts["zh"])
