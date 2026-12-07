import secrets
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    AnswerCandidate, DocComment, KnowledgeBase, KnowledgeShare, OnboardingTask,
    PermissionRequest, QualityAudit, QueryShare, SearchHistory, SearchHot,
    TeamMember, TeamSpace, TenantHealth, UsageReport, User,
)
from app.schemas.collab import (
    AnswerCandidateIn, CommentIn, KnowledgeShareIn, OnboardingIn, PermissionDecisionIn,
    PermissionRequestIn, QueryShareIn, QualityAuditIn, SearchEventIn, TeamMemberIn,
    TeamSpaceIn,
)
from app.services.audit import log
from app.services.enterprise import ws_id
from app.services.notification import notify_users

router = APIRouter(prefix="/collab", tags=["协作与精细化运营"])


# ---------- P0: 文档评论 / @提及 ----------

@router.get("/documents/{doc_id}/comments")
def comments(doc_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(DocComment)
        .filter(DocComment.doc_id == doc_id)
        .order_by(DocComment.id.asc())
        .all()
    )
    return rows


@router.post("/documents/{doc_id}/comments", status_code=201)
def add_comment(
    doc_id: int,
    payload: CommentIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = DocComment(
        workspace_id=ws_id(user), doc_id=doc_id, user_id=user.id,
        content=payload.content, quote=payload.quote,
        mentions=payload.mentions, parent_id=payload.parent_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    if payload.mentions:
        notify_users(
            db, payload.mentions, "mention", "文档评论中提及你",
            f"在文档 #{doc_id} 的评论中被提及：{payload.content[:80]}", link="/knowledge",
        )
    log(db, "add_comment", user.id, "document", str(doc_id))
    return row


@router.post("/comments/{comment_id}/resolve")
def resolve_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(DocComment).filter(DocComment.id == comment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="评论不存在")
    row.resolved = not row.resolved
    db.commit()
    return {"resolved": row.resolved}


# ---------- P0: 权限申请审批 ----------

@router.post("/permission-requests", status_code=201)
def request_permission(
    payload: PermissionRequestIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = PermissionRequest(
        workspace_id=ws_id(user), user_id=user.id,
        base_id=payload.base_id, doc_id=payload.doc_id, reason=payload.reason,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    admins = [u.id for u in db.query(User).filter(User.role == "admin").all()]
    notify_users(db, admins, "permission", "权限申请", f"{user.email} 申请访问知识库 #{payload.base_id}", link="/collab")
    return {"id": row.id, "status": row.status}


@router.get("/permission-requests")
def permission_requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = db.query(PermissionRequest)
    if user.role != "admin":
        query = query.filter(PermissionRequest.user_id == user.id)
    return query.order_by(PermissionRequest.id.desc()).limit(100).all()


@router.post("/permission-requests/{request_id}/decision")
def decide_permission(
    request_id: int,
    payload: PermissionDecisionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if user.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="无权审批")
    row = db.query(PermissionRequest).filter(PermissionRequest.id == request_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="申请不存在")
    row.status = "approved" if payload.approved else "rejected"
    row.reviewed_by = user.id
    row.review_note = payload.note
    row.reviewed_at = datetime.utcnow()
    if payload.approved and row.base_id:
        base = db.query(KnowledgeBase).filter(KnowledgeBase.id == row.base_id).first()
        if base:
            acl = list(base.acl or [])
            email = db.query(User).filter(User.id == row.user_id).first().email
            if email not in acl:
                acl.append(email)
                base.acl = acl
    db.commit()
    notify_users(
        db, [row.user_id], "permission", "权限申请结果",
        f"你的权限申请已{'通过' if payload.approved else '被拒绝'}", link="/knowledge",
    )
    return {"status": row.status}


# ---------- P0: 问答分享与嵌入 ----------

@router.post("/shares", status_code=201)
def create_share(
    payload: QueryShareIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    token = secrets.token_urlsafe(16)
    row = QueryShare(
        token=token, workspace_id=ws_id(user), user_id=user.id,
        question=payload.question, answer=payload.answer, sources=payload.sources,
        expires_at=datetime.utcnow() + timedelta(hours=payload.ttl_hours),
    )
    db.add(row)
    db.commit()
    return {"token": token, "url": f"/share/{token}"}


@router.get("/shares/{token}")
def get_share(token: str, db: Session = Depends(get_db)):
    row = db.query(QueryShare).filter(QueryShare.token == token).first()
    if not row or (row.expires_at and row.expires_at < datetime.utcnow()):
        raise HTTPException(status_code=404, detail="分享不存在或已过期")
    row.views = (row.views or 0) + 1
    db.commit()
    return {
        "question": row.question, "answer": row.answer,
        "sources": row.sources or [], "views": row.views,
    }


@router.get("/shares")
def list_shares(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(QueryShare)
        .filter(QueryShare.user_id == user.id)
        .order_by(QueryShare.id.desc())
        .limit(50)
        .all()
    )


# ---------- P1: 搜索体验层 ----------

@router.post("/search-events", status_code=201)
def record_search(
    payload: SearchEventIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.add(SearchHistory(
        user_id=user.id, workspace_id=ws_id(user),
        query=payload.query, result_count=payload.result_count,
    ))
    ws = ws_id(user)
    hot = (
        db.query(SearchHot)
        .filter(SearchHot.workspace_id == ws, SearchHot.query == payload.query)
        .first()
    )
    if hot:
        hot.count = (hot.count or 0) + 1
        hot.updated_at = datetime.utcnow()
    else:
        db.add(SearchHot(workspace_id=ws, query=payload.query, count=1))
    db.commit()
    return {"message": "记录成功"}


@router.get("/search-suggest")
def search_suggest(q: str = "", db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not q:
        return []
    rows = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user.id, SearchHistory.query.like(f"%{q}%"))
        .order_by(SearchHistory.id.desc())
        .limit(8)
        .all()
    )
    hots = (
        db.query(SearchHot)
        .filter(SearchHot.workspace_id == ws_id(user), SearchHot.query.like(f"%{q}%"))
        .order_by(SearchHot.count.desc())
        .limit(5)
        .all()
    )
    result = []
    seen = set()
    for row in list(rows) + list(hots):
        if row.query not in seen:
            seen.add(row.query)
            result.append({"query": row.query})
    return result


@router.get("/search-hot")
def search_hot(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(SearchHot)
        .filter(SearchHot.workspace_id == ws_id(user))
        .order_by(SearchHot.count.desc())
        .limit(10)
        .all()
    )
    return [{"query": r.query, "count": r.count} for r in rows]


@router.get("/search-history")
def search_history(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(SearchHistory)
        .filter(SearchHistory.user_id == user.id)
        .order_by(SearchHistory.id.desc())
        .limit(20)
        .all()
    )
    return [{"query": r.query, "result_count": r.result_count, "created_at": r.created_at} for r in rows]


# ---------- P1: 团队空间与受控共享 ----------

@router.get("/teams")
def teams(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(TeamSpace).filter(TeamSpace.workspace_id == ws_id(user)).all()
    return [
        {
            "id": r.id, "name": r.name, "description": r.description, "owner_id": r.owner_id,
            "members": [m.user_id for m in db.query(TeamMember).filter(TeamMember.team_id == r.id).all()],
        }
        for r in rows
    ]


@router.post("/teams", status_code=201)
def create_team(
    payload: TeamSpaceIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = TeamSpace(workspace_id=ws_id(user), owner_id=payload.owner_id or user.id, **payload.model_dump(exclude={"owner_id"}))
    db.add(row)
    db.flush()
    db.add(TeamMember(team_id=row.id, user_id=user.id, role="owner"))
    db.commit()
    return {"id": row.id, "name": row.name}


@router.post("/teams/{team_id}/members")
def add_team_members(
    team_id: int,
    payload: TeamMemberIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    existing = {m.user_id for m in db.query(TeamMember).filter(TeamMember.team_id == team_id).all()}
    for uid in payload.user_ids:
        if uid not in existing:
            db.add(TeamMember(team_id=team_id, user_id=uid))
    db.commit()
    return {"message": "成员已添加"}


@router.post("/knowledge-shares", status_code=201)
def share_knowledge(
    payload: KnowledgeShareIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = KnowledgeShare(created_by=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "base_id": row.base_id}


@router.get("/knowledge-shares")
def knowledge_shares(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    team_ids = [t.id for t in db.query(TeamSpace).filter(TeamSpace.workspace_id == ws_id(user)).all()]
    return (
        db.query(KnowledgeShare)
        .filter((KnowledgeShare.from_team_id.in_(team_ids)) | (KnowledgeShare.to_team_id.in_(team_ids)))
        .all()
    )


# ---------- P1: 客户成功 ----------

@router.get("/tenant-health")
def tenant_health(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(TenantHealth)
        .filter(TenantHealth.workspace_id == ws_id(user))
        .order_by(TenantHealth.id.desc())
        .limit(12)
        .all()
    )
    if rows:
        return rows
    return _compute_tenant_health(db, ws_id(user))


def _compute_tenant_health(db: Session, workspace_id: int) -> list[dict]:
    from app.db.models import Feedback, QueryLog

    now = datetime.utcnow()
    period = now.strftime("%Y-%m")
    queries = db.query(QueryLog).filter(QueryLog.created_at >= now - timedelta(days=30)).all()
    feedbacks = db.query(Feedback).filter(Feedback.created_at >= now - timedelta(days=30)).all()
    feedback_avg = sum(f.rating for f in feedbacks if f.rating) / max(1, len([f for f in feedbacks if f.rating]))
    score = min(100, 30 + len(queries) // 5 + int(feedback_avg * 10))
    risk = "low" if score >= 70 else "medium" if score >= 40 else "high"
    return [{
        "period": period, "score": score, "active_users": 1,
        "queries": len(queries), "docs_added": 0,
        "feedback_avg": round(feedback_avg, 2), "risk": risk,
        "detail": {}, "workspace_id": workspace_id,
    }]


@router.post("/tenant-health/refresh")
def refresh_tenant_health(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    item = _compute_tenant_health(db, ws_id(user))[0]
    db.add(TenantHealth(**item))
    db.commit()
    return item


@router.post("/usage-reports")
def create_usage_report(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    health = _compute_tenant_health(db, ws_id(user))[0]
    period = health["period"]
    content = (
        f"# {period} 使用报告\n\n"
        f"- 问答次数：{health['queries']}\n"
        f"- 平均评分：{health['feedback_avg']}\n"
        f"- 健康分：{health['score']}（风险 {health['risk']}）\n"
    )
    row = UsageReport(workspace_id=ws_id(user), period=period, content=content, metrics=health)
    db.add(row)
    db.commit()
    return {"id": row.id, "content": content}


@router.get("/usage-reports")
def usage_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(UsageReport)
        .filter(UsageReport.workspace_id == ws_id(user))
        .order_by(UsageReport.id.desc())
        .all()
    )


# ---------- P1: 知识质量巡检 ----------

@router.post("/quality-audits", status_code=201)
def create_audit(
    doc_id: int,
    payload: QualityAuditIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = QualityAudit(
        workspace_id=ws_id(user), doc_id=doc_id, auditor_id=user.id,
        **payload.model_dump(), audited_at=datetime.utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/quality-audits")
def quality_audits(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(QualityAudit)
        .filter(QualityAudit.workspace_id == ws_id(user))
        .order_by(QualityAudit.id.desc())
        .limit(100)
        .all()
    )


# ---------- P2: 新手引导 ----------

@router.get("/onboarding")
def onboarding(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tasks = db.query(OnboardingTask).filter(
        (OnboardingTask.workspace_id == ws_id(user)) | (OnboardingTask.workspace_id.is_(None))
    ).all()
    if tasks:
        return tasks
    defaults = [
        ("upload_doc", "上传第一篇文档", "在知识管理中上传文档", "/knowledge"),
        ("first_query", "完成首次问答", "在智能问答中提问", "/chat"),
        ("invite_member", "邀请团队成员", "在工作空间中邀请成员", "/workspace"),
        ("api_key", "创建 API 密钥", "在开放 API 中生成密钥", "/api-keys"),
    ]
    created = []
    for key, title, desc, url in defaults:
        row = OnboardingTask(
            workspace_id=ws_id(user), key=key, title=title,
            description=desc, target_url=url,
        )
        db.add(row)
        created.append(row)
    db.commit()
    return created


@router.post("/onboarding/{task_id}/complete")
def complete_onboarding(
    task_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(OnboardingTask).filter(OnboardingTask.id == task_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="任务不存在")
    row.completed = True
    row.completed_by = user.id
    row.completed_at = datetime.utcnow()
    db.commit()
    return {"completed": True}


# ---------- P2: 答案质量标注 ----------

@router.post("/answer-candidates", status_code=201)
def create_candidate(
    payload: AnswerCandidateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = AnswerCandidate(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/answer-candidates")
def answer_candidates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(AnswerCandidate)
        .filter(AnswerCandidate.workspace_id == ws_id(user))
        .order_by(AnswerCandidate.id.desc())
        .limit(100)
        .all()
    )


@router.post("/answer-candidates/{candidate_id}/select")
def select_candidate(
    candidate_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(AnswerCandidate).filter(AnswerCandidate.id == candidate_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="候选答案不存在")
    db.query(AnswerCandidate).filter(
        AnswerCandidate.question == row.question,
        AnswerCandidate.workspace_id == ws_id(user),
    ).update({"selected": False}, synchronize_session=False)
    row.selected = True
    db.commit()
    return {"selected": True}
