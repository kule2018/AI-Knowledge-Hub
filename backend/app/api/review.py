from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    ApprovalAction, ApprovalFlow, ApprovalInstance, Document, User,
)
from app.schemas.knowledge import DocumentOut
from app.schemas.product import ReviewDecisionIn, ReviewSubmitIn
from app.services.acl import can_access, visible_base_ids
from app.services.audit import log
from app.services.enterprise import ws_id
from app.services.notification import notify_users
from app.services.tasks import enqueue

router = APIRouter(prefix="/review", tags=["文档审核"])


def _approval_progress(db: Session, doc_id: int) -> dict | None:
    inst = (
        db.query(ApprovalInstance)
        .filter(ApprovalInstance.doc_id == doc_id)
        .order_by(ApprovalInstance.id.desc())
        .first()
    )
    if not inst:
        return None
    flow = db.query(ApprovalFlow).filter(ApprovalFlow.id == inst.flow_id).first()
    return {
        "instance_id": inst.id,
        "status": inst.status,
        "current_step": inst.current_step,
        "total_steps": len(flow.steps) if flow and flow.steps else 0,
    }


@router.get("/queue")
def review_queue(
    status: str = "pending",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    visible = visible_base_ids(db, user)
    rows = (
        db.query(Document)
        .filter(Document.base_id.in_(visible), Document.review_status == status)
        .order_by(Document.submitted_at.desc())
        .all()
    )
    return {
        "items": [
            {**DocumentOut.model_validate(row).model_dump(), "approval": _approval_progress(db, row.id)}
            for row in rows
        ],
        "total": len(rows),
    }


@router.post("/documents/{doc_id}/submit")
def submit_review(
    doc_id: int,
    payload: ReviewSubmitIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    if not can_access(db, user, doc.base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")
    doc.review_status = "pending"
    doc.status = "pending_review"
    doc.review_note = payload.note
    doc.submitted_at = datetime.utcnow()
    workspace_id = doc.workspace_id or ws_id(user)
    flow = (
        db.query(ApprovalFlow)
        .filter(ApprovalFlow.workspace_id == workspace_id, ApprovalFlow.enabled.is_(True))
        .first()
    )
    approval = None
    if flow and flow.steps:
        approval = ApprovalInstance(
            workspace_id=workspace_id,
            doc_id=doc.id,
            flow_id=flow.id,
            current_step=0,
            status="pending",
        )
        db.add(approval)
        db.flush()
        doc.review_status = "in_approval"
        first_role = flow.steps[0].get("role", "admin")
        approvers = [row.id for row in db.query(User).filter(User.role == first_role).all()]
        notify_users(
            db, approvers or [user.id], "approval", "待审批文档",
            f"{doc.name} 等待 {first_role} 审批（第 1/{len(flow.steps)} 级）", link="/approval-flows",
        )
    else:
        admins = [row.id for row in db.query(User).filter(User.role == "admin").all()]
        notify_users(db, admins, "review", "待审核文档", f"{doc.name} 已提交发布审核", link="/review")
    log(
        db, "submit_review", user.id, "document", str(doc_id),
        {"approval_instance": approval.id if approval else None},
    )
    db.commit()
    return {
        "message": "已提交审核",
        "status": doc.review_status,
        "approval": _approval_progress(db, doc_id),
    }


@router.post("/documents/{doc_id}/decision")
def review_decision(
    doc_id: int,
    payload: ReviewDecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="需要管理员或知识管理员权限")
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    task_id = None
    instance = (
        db.query(ApprovalInstance)
        .filter(ApprovalInstance.doc_id == doc_id, ApprovalInstance.status == "pending")
        .order_by(ApprovalInstance.id.desc())
        .first()
    )
    if instance:
        flow = db.query(ApprovalFlow).filter(ApprovalFlow.id == instance.flow_id).first()
        steps = flow.steps if flow and flow.steps else []
        db.add(
            ApprovalAction(
                instance_id=instance.id, approver_id=user.id,
                step=instance.current_step,
                decision="approved" if payload.approved else "rejected",
                comment=payload.note or "",
            )
        )
        if not payload.approved:
            instance.status = "rejected"
            doc.review_status = "rejected"
        elif instance.current_step + 1 >= len(steps):
            instance.status = "approved"
            doc.review_status = "approved"
            doc.status = "pending"
            doc.error = ""
            task_id = enqueue("process_document", doc.id)
        else:
            instance.current_step += 1
            next_role = steps[instance.current_step].get("role", "admin")
            approvers = [row.id for row in db.query(User).filter(User.role == next_role).all()]
            notify_users(
                db, approvers or [user.id], "approval", "待审批文档",
                f"{doc.name} 流转至 {next_role}（第 {instance.current_step + 1}/{len(steps)} 级）",
                link="/approval-flows",
            )
    else:
        doc.review_status = "approved" if payload.approved else "rejected"
        if payload.approved:
            doc.status = "pending"
            doc.error = ""
            task_id = enqueue("process_document", doc.id)
    doc.reviewer_id = user.id
    doc.review_note = payload.note
    doc.reviewed_at = datetime.utcnow()
    notify_users(
        db, [user.id], "review",
        "文档审核结果", f"{doc.name} {'已通过' if payload.approved else '未通过'}审核",
        link="/review",
    )
    log(
        db, "review_document", user.id, "document", str(doc_id),
        {"approved": payload.approved, "task_id": task_id},
    )
    db.commit()
    return {
        "message": "审核完成",
        "review_status": doc.review_status,
        "task_id": task_id,
        "approval": _approval_progress(db, doc_id),
    }
