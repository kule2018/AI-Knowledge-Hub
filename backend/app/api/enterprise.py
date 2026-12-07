from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.security import create_access_token
from app.db.models import (
    AgentSchedule, AgentTemplate, ApprovalFlow, ApprovalInstance, BackupSnapshot,
    BotIntegration, ConfigExperiment, Connector, ConnectorLog, DlpRule,
    Document, EntityMerge, EntitySchema, KnowledgeBase, QueryLog,
    RelationReview, RetrievalConfig, SsoConfig, UsageRecord, User, Webhook,
    Workspace, WorkspaceMember,
)
from app.schemas.enterprise import (
    AcceptInviteIn, AgentScheduleIn, AgentTemplateIn, BotIn, BotMessageIn,
    ConfigIn, ConnectorIn, DlpRuleIn, EntityMergeIn, EntitySchemaIn,
    ExperimentIn, InvitationIn, LifecycleIn, MemberIn, RelationReviewIn,
    SsoIn, WebhookIn, WorkspaceIn,
)
from app.services.audit import log
from app.services.notification import notify_users
from app.services.tasks import enqueue
from app.services.enterprise import (
    accept_invitation, backup_export, backup_import, check_quota,
    create_invitation, dispatch_webhook, dlp_check, is_member,
    record_usage, sso_authorize_url, sync_connector, ws_id,
)
router = APIRouter(prefix="/enterprise", tags=["企业级平台能力"])
identity_router = APIRouter(prefix="/identity", tags=["企业身份与机器人"])


def _require_member(db: Session, workspace_id: int, user: User) -> None:
    if not is_member(db, workspace_id, user.id) and user.role != "admin":
        raise HTTPException(status_code=403, detail="不属于该工作空间")


# ---------- 工作空间 ----------

@router.get("/workspaces")
def workspaces(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if user.role == "admin":
        rows = db.query(Workspace).all()
    else:
        ids = [m.workspace_id for m in db.query(WorkspaceMember).filter(WorkspaceMember.user_id == user.id).all()]
        rows = db.query(Workspace).filter(Workspace.id.in_(ids)).all()
    return [
        {
            "id": row.id, "name": row.name, "slug": row.slug, "plan": row.plan,
            "quota_docs": row.quota_docs, "quota_users": row.quota_users,
            "rate_limit_per_minute": row.rate_limit_per_minute,
            "watermark_enabled": row.watermark_enabled,
            "download_disabled": row.download_disabled,
            "retention_days": row.retention_days,
            "current": row.id == user.current_workspace_id,
        }
        for row in rows
    ]


@router.post("/workspaces", status_code=201)
def create_workspace(
    payload: WorkspaceIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if db.query(Workspace).filter(Workspace.slug == payload.slug).first():
        raise HTTPException(status_code=400, detail="工作空间标识已存在")
    workspace = Workspace(**payload.model_dump())
    db.add(workspace)
    db.flush()
    db.add(WorkspaceMember(workspace_id=workspace.id, user_id=user.id, role="admin"))
    log(db, "create_workspace", user.id, "workspace", str(workspace.id))
    db.commit()
    return {"id": workspace.id, "name": workspace.name, "slug": workspace.slug}


@router.post("/workspaces/{workspace_id}/switch")
def switch_workspace(
    workspace_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_member(db, workspace_id, user)
    user.current_workspace_id = workspace_id
    db.commit()
    return {"message": "已切换工作空间", "workspace_id": workspace_id}


@router.get("/workspaces/{workspace_id}/members")
def members(
    workspace_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_member(db, workspace_id, user)
    rows = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id).all()
    return [
        {
            "id": row.id, "workspace_id": row.workspace_id, "user_id": row.user_id,
            "role": row.role, "status": row.status,
            "email": db.query(User).filter(User.id == row.user_id).first().email,
        }
        for row in rows
    ]


@router.post("/workspaces/{workspace_id}/members", status_code=201)
def add_member(
    workspace_id: int,
    payload: MemberIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_member(db, workspace_id, user)
    if not check_quota(db, workspace_id, User, "quota_users"):
        raise HTTPException(status_code=400, detail="成员配额已用尽")
    target = db.query(User).filter(User.email == payload.email).first()
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在，请先注册或发送邀请")
    member = WorkspaceMember(workspace_id=workspace_id, user_id=target.id, role=payload.role)
    db.add(member)
    db.commit()
    return {"id": member.id, "workspace_id": workspace_id, "user_id": target.id, "role": member.role}


@router.delete("/workspaces/{workspace_id}/members/{user_id}")
def remove_member(
    workspace_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_member(db, workspace_id, user)
    db.query(WorkspaceMember).filter(
        WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id
    ).delete()
    db.commit()
    return {"message": "成员已移除"}


@router.get("/workspaces/{workspace_id}/quota")
def quota(
    workspace_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_member(db, workspace_id, user)
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    return {
        "docs": db.query(Document).filter(Document.workspace_id == workspace_id).count(),
        "quota_docs": workspace.quota_docs,
        "bases": db.query(KnowledgeBase).filter(KnowledgeBase.workspace_id == workspace_id).count(),
        "members": db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id).count(),
        "quota_users": workspace.quota_users,
    }


@router.post("/invitations", status_code=201)
def invite(
    payload: InvitationIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = create_invitation(db, ws_id(user), payload.email, payload.role, payload.expires_days)
    db.commit()
    return {
        "id": item.id, "workspace_id": item.workspace_id, "email": item.email,
        "role": item.role, "token": item.token, "expires_at": item.expires_at,
        "accepted_by": item.accepted_by,
    }


@router.get("/invitations")
def invitations(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.db.models import Invitation

    rows = db.query(Invitation).filter(Invitation.workspace_id == ws_id(user)).all()
    return [
        {
            "id": row.id, "workspace_id": row.workspace_id, "email": row.email,
            "role": row.role, "token": row.token, "expires_at": row.expires_at,
            "accepted_by": row.accepted_by,
        }
        for row in rows
    ]


@router.post("/invitations/accept")
def accept_invite(
    payload: AcceptInviteIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        member = accept_invitation(db, payload.token, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"workspace_id": member.workspace_id, "role": member.role}


# ---------- 连接器 ----------

@router.get("/connectors")
def connectors(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Connector).filter(Connector.workspace_id == ws_id(user)).all()
    return [
        {
            "id": r.id, "workspace_id": r.workspace_id, "name": r.name, "type": r.type,
            "config": r.config, "status": r.status,
            "sync_interval_minutes": r.sync_interval_minutes,
            "last_sync_at": r.last_sync_at, "next_sync_at": r.next_sync_at,
        }
        for r in rows
    ]


@router.post("/connectors", status_code=201)
def create_connector(
    payload: ConnectorIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = Connector(
        workspace_id=ws_id(user), created_by=user.id,
        next_sync_at=datetime.utcnow() + timedelta(minutes=payload.sync_interval_minutes),
        **payload.model_dump(),
    )
    db.add(item)
    db.commit()
    return {"id": item.id, "name": item.name, "type": item.type}


@router.post("/connectors/{connector_id}/sync")
def sync_now(
    connector_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        result = sync_connector(db, connector_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return {"status": result.status, "added": result.added, "updated": result.updated, "failed": result.failed, "message": result.message}


@router.get("/connectors/{connector_id}/logs")
def connector_logs(
    connector_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = db.query(ConnectorLog).filter(ConnectorLog.connector_id == connector_id).order_by(ConnectorLog.id.desc()).all()
    return [{"id": r.id, "status": r.status, "added": r.added, "updated": r.updated, "failed": r.failed, "message": r.message, "created_at": r.created_at} for r in rows]


@router.delete("/connectors/{connector_id}")
def delete_connector(
    connector_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(Connector).filter(Connector.id == connector_id, Connector.workspace_id == ws_id(user)).delete()
    db.commit()
    return {"message": "连接器已删除"}


# ---------- 身份与合规 ----------

@router.get("/sso")
def get_sso(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(SsoConfig).filter(SsoConfig.workspace_id == ws_id(user)).first()
    return row or {"workspace_id": ws_id(user), "provider": "oidc", "enabled": False}


@router.put("/sso")
def put_sso(
    payload: SsoIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(SsoConfig).filter(SsoConfig.workspace_id == ws_id(user)).first()
    if not row:
        row = SsoConfig(workspace_id=ws_id(user))
        db.add(row)
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    db.commit()
    return {"message": "SSO 配置已保存"}


@router.get("/sso/authorize")
def sso_url(
    redirect_uri: str = "http://localhost:5173/login",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(SsoConfig).filter(SsoConfig.workspace_id == ws_id(user)).first()
    if not row or not row.enabled:
        raise HTTPException(status_code=400, detail="SSO 未启用")
    return {"url": sso_authorize_url(row, redirect_uri)}


@identity_router.post("/sso/callback")
def sso_callback(
    code: str,
    email: str,
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.email == email).first()
    if not target:
        target = User(email=email, password_hash="$sso$", display_name=email.split("@")[0], role="member")
        db.add(target)
        db.commit()
        db.refresh(target)
    return {"access_token": create_access_token({"sub": target.email, "role": target.role}), "token_type": "bearer"}


@identity_router.get("/scim/Users")
def scim_users(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return [{"id": u.id, "userName": u.email, "displayName": u.display_name, "active": u.is_active} for u in db.query(User).all()]


@identity_router.post("/scim/Users", status_code=201)
def scim_create(
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    email = payload.get("userName", "")
    if not email:
        raise HTTPException(status_code=400, detail="userName 必填")
    target = db.query(User).filter(User.email == email).first()
    if not target:
        target = User(email=email, password_hash="$scim$", display_name=payload.get("displayName", ""), role="member")
        db.add(target)
        db.commit()
    return {"id": target.id, "userName": target.email, "active": target.is_active}


@identity_router.patch("/scim/Users/{user_id}")
def scim_update(
    user_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在")
    if "active" in payload:
        target.is_active = bool(payload["active"])
    if "displayName" in payload:
        target.display_name = payload["displayName"]
    db.commit()
    return {"id": target.id, "userName": target.email, "active": target.is_active}


@router.get("/dlp-rules")
def dlp_rules(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(DlpRule).filter(DlpRule.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "name": r.name, "pattern": r.pattern, "action": r.action, "enabled": r.enabled} for r in rows]


@router.post("/dlp-rules", status_code=201)
def create_dlp(
    payload: DlpRuleIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = DlpRule(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}


@router.delete("/dlp-rules/{rule_id}")
def delete_dlp(
    rule_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(DlpRule).filter(DlpRule.id == rule_id, DlpRule.workspace_id == ws_id(user)).delete()
    db.commit()
    return {"message": "规则已删除"}


@router.post("/dlp-check")
def check_dlp(
    text: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    masked, blocked = dlp_check(db, ws_id(user), text)
    return {"masked": masked, "blocked": blocked}


# ---------- 生命周期 ----------

@router.get("/lifecycle")
def lifecycle(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Document).filter(
        Document.workspace_id == ws_id(user),
        Document.lifecycle_status.in_(["active", "expired", "archived"]),
    ).all()
    return [
        {
            "id": r.id, "name": r.name, "owner_id": r.owner_id,
            "expires_at": r.expires_at, "last_accessed_at": r.last_accessed_at,
            "lifecycle_status": r.lifecycle_status,
        }
        for r in rows
    ]


@router.patch("/lifecycle/{doc_id}")
def update_lifecycle(
    doc_id: int,
    payload: LifecycleIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.workspace_id == ws_id(user)).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    doc.owner_id = payload.owner_id if payload.owner_id is not None else doc.owner_id
    doc.expires_at = payload.expires_at if payload.expires_at is not None else doc.expires_at
    doc.lifecycle_status = payload.lifecycle_status
    db.commit()
    return {"v": doc.version}


@router.post("/lifecycle/{doc_id}/archive")
def archive_doc(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id, Document.workspace_id == ws_id(user)).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    doc.lifecycle_status = "archived"
    db.commit()
    return {"message": "文档已归档"}


# ---------- 审批流 ----------

@router.get("/approval-flows")
def approval_flows(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(ApprovalFlow).filter(ApprovalFlow.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "name": r.name, "steps": r.steps, "enabled": r.enabled} for r in rows]


@router.post("/approval-flows", status_code=201)
def create_flow(
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = ApprovalFlow(
        workspace_id=ws_id(user), name=payload.get("name", "默认流程"),
        steps=payload.get("steps", [{"role": "admin"}, {"role": "manager"}]),
        enabled=payload.get("enabled", True),
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}


@router.get("/approvals")
def approvals(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(ApprovalInstance).filter(ApprovalInstance.workspace_id == ws_id(user)).all()
    return [
        {"id": r.id, "doc_id": r.doc_id, "flow_id": r.flow_id, "current_step": r.current_step, "status": r.status}
        for r in rows
    ]


@router.post("/approvals/{instance_id}/decision")
def approval_decision(
    instance_id: int,
    decision: str = "approved",
    comment: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.db.models import ApprovalAction

    instance = db.query(ApprovalInstance).filter(ApprovalInstance.id == instance_id).first()
    if not instance:
        raise HTTPException(status_code=404, detail="审批实例不存在")
    db.add(ApprovalAction(instance_id=instance.id, approver_id=user.id, step=instance.current_step, decision=decision, comment=comment))
    flow = db.query(ApprovalFlow).filter(ApprovalFlow.id == instance.flow_id).first()
    steps = flow.steps if flow else []
    task_id = None
    if decision == "rejected":
        instance.status = "rejected"
    elif instance.current_step + 1 >= len(steps):
        instance.status = "approved"
        doc = db.query(Document).filter(Document.id == instance.doc_id).first()
        if doc:
            doc.review_status = "approved"
            doc.status = "pending"
            doc.error = ""
            task_id = enqueue("process_document", doc.id)
    else:
        instance.current_step += 1
        next_step = steps[instance.current_step] if instance.current_step < len(steps) else {}
        next_role = next_step.get("role", "admin")
        notify_users(
            db, [user.id], "approval", "待审批文档",
            f"文档审批流转至 {next_role}（第 {instance.current_step + 1}/{len(steps)} 级）",
            link="/approval-flows",
        )
    db.commit()
    return {"status": instance.status, "current_step": instance.current_step, "task_id": task_id}


# ---------- 配置中心与可观测性 ----------

@router.get("/configs")
def configs(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(RetrievalConfig).filter(RetrievalConfig.workspace_id == ws_id(user)).order_by(RetrievalConfig.id.desc()).all()
    return [{"id": r.id, "name": r.name, "config": r.config, "version": r.version, "status": r.status, "created_at": r.created_at} for r in rows]


@router.post("/configs", status_code=201)
def create_config(
    payload: ConfigIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    latest = db.query(RetrievalConfig).filter(RetrievalConfig.workspace_id == ws_id(user), RetrievalConfig.name == payload.name).order_by(RetrievalConfig.version.desc()).first()
    row = RetrievalConfig(
        workspace_id=ws_id(user), name=payload.name, config=payload.config,
        version=(latest.version + 1) if latest else 1, created_by=user.id,
    )
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name, "version": row.version}


@router.post("/configs/{config_id}/activate")
def activate_config(
    config_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(RetrievalConfig).filter(RetrievalConfig.id == config_id, RetrievalConfig.workspace_id == ws_id(user)).first()
    if not row:
        raise HTTPException(status_code=404, detail="配置不存在")
    db.query(RetrievalConfig).filter(RetrievalConfig.workspace_id == ws_id(user), RetrievalConfig.status == "active").update({RetrievalConfig.status: "archived"})
    row.status = "active"
    db.commit()
    return {"message": "配置已激活"}


@router.get("/experiments")
def experiments(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(ConfigExperiment).filter(ConfigExperiment.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "name": r.name, "config_a_id": r.config_a_id, "config_b_id": r.config_b_id, "status": r.status, "metrics": r.metrics} for r in rows]


@router.post("/experiments", status_code=201)
def create_experiment(
    payload: ExperimentIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = ConfigExperiment(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}


@router.post("/experiments/{experiment_id}/finish")
def finish_experiment(
    experiment_id: int,
    winner_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(ConfigExperiment).filter(ConfigExperiment.id == experiment_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="实验不存在")
    row.status = "finished"
    row.metrics = {"winner": winner_id, "decided_by": user.id}
    db.commit()
    return {"status": row.status, "winner": winner_id}


@router.get("/usage")
def usage(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(UsageRecord).filter(UsageRecord.workspace_id == ws_id(user)).order_by(UsageRecord.id.desc()).limit(100).all()
    return [
        {
            "id": r.id, "endpoint": r.endpoint, "tokens_in": r.tokens_in,
            "tokens_out": r.tokens_out, "cost": r.cost, "latency_ms": r.latency_ms,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/metrics")
def metrics(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    workspace = db.query(Workspace).filter(Workspace.id == ws_id(user)).first()
    queries = db.query(QueryLog).filter(QueryLog.base_id.in_([b.id for b in db.query(KnowledgeBase).filter(KnowledgeBase.workspace_id == ws_id(user)).all()])).count()
    cost = sum(r.cost or 0 for r in db.query(UsageRecord).filter(UsageRecord.workspace_id == ws_id(user)).all())
    text = (
        "# HELP khub_queries_total Total RAG queries\n"
        f"khub_queries_total {queries}\n"
        "# HELP khub_estimated_cost_usd Estimated cost\n"
        f"khub_estimated_cost_usd {cost:.6f}\n"
        f"khub_workspace_users{{workspace=\"{workspace.slug}\"}} {db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace.id).count()}\n"
    )
    return Response(content=text, media_type="text/plain")


# ---------- 图谱治理 ----------

@router.get("/entity-schemas")
def entity_schemas(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(EntitySchema).filter(EntitySchema.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "name": r.name, "entity_type": r.entity_type, "color": r.color, "rules": r.rules} for r in rows]


@router.post("/entity-schemas", status_code=201)
def create_schema(
    payload: EntitySchemaIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = EntitySchema(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}


@router.get("/entity-merges")
def entity_merges(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(EntityMerge).filter(EntityMerge.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "source_ids": r.source_ids, "target_id": r.target_id, "status": r.status} for r in rows]


@router.post("/entity-merges", status_code=201)
def create_merge(
    payload: EntityMergeIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = EntityMerge(workspace_id=ws_id(user), created_by=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "status": row.status}


@router.post("/entity-merges/{merge_id}/apply")
def apply_merge(
    merge_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(EntityMerge).filter(EntityMerge.id == merge_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="合并任务不存在")
    from app.db.models import GraphEdge, GraphNode

    target = db.query(GraphNode).filter(GraphNode.id == row.target_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="目标实体不存在")
    for source_id in row.source_ids or []:
        source = db.query(GraphNode).filter(GraphNode.id == source_id).first()
        if not source:
            continue
        for edge in db.query(GraphEdge).filter(GraphEdge.source_id == source_id).all():
            edge.source_id = target.id
        for edge in db.query(GraphEdge).filter(GraphEdge.target_id == source_id).all():
            edge.target_id = target.id
        db.delete(source)
    row.status = "applied"
    db.commit()
    return {"message": "实体已合并"}


@router.get("/relation-reviews")
def relation_reviews(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(RelationReview).filter(RelationReview.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "edge_id": r.edge_id, "decision": r.decision} for r in rows]


@router.post("/relation-reviews", status_code=201)
def create_review(
    payload: RelationReviewIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = RelationReview(workspace_id=ws_id(user), reviewer_id=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "decision": row.decision}


# ---------- Agent 模板与生态 ----------

@router.get("/agent-templates")
def agent_templates(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(AgentTemplate).filter(AgentTemplate.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "name": r.name, "description": r.description, "config": r.config, "is_public": r.is_public} for r in rows]


@router.post("/agent-templates", status_code=201)
def create_template(
    payload: AgentTemplateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = AgentTemplate(workspace_id=ws_id(user), created_by=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name}


@router.get("/agent-schedules")
def agent_schedules(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(AgentSchedule).filter(AgentSchedule.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "template_id": r.template_id, "cron": r.cron, "enabled": r.enabled, "last_run_at": r.last_run_at} for r in rows]


@router.post("/agent-schedules", status_code=201)
def create_schedule(
    payload: AgentScheduleIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = AgentSchedule(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "cron": row.cron}


@router.get("/webhooks")
def webhooks(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Webhook).filter(Webhook.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "url": r.url, "events": r.events, "enabled": r.enabled} for r in rows]


@router.post("/webhooks", status_code=201)
def create_webhook(
    payload: WebhookIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = Webhook(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "url": row.url}


@router.post("/webhooks/{webhook_id}/test")
def test_webhook(
    webhook_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    dispatch_webhook(db, ws_id(user), "test", {"webhook_id": webhook_id, "by": user.email})
    return {"message": "测试事件已入队"}


@router.get("/bots")
def bots(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(BotIntegration).filter(BotIntegration.workspace_id == ws_id(user)).all()
    return [{"id": r.id, "provider": r.provider, "enabled": r.enabled, "config": r.config} for r in rows]


@router.post("/bots", status_code=201)
def create_bot(
    payload: BotIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = BotIntegration(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    return {"id": row.id, "provider": row.provider}


@identity_router.post("/bots/{provider}/callback")
def bot_callback(
    provider: str,
    payload: BotMessageIn,
    db: Session = Depends(get_db),
):
    bot = db.query(BotIntegration).filter(BotIntegration.provider == provider, BotIntegration.enabled.is_(True)).first()
    if not bot or (bot.token and bot.token != payload.token):
        raise HTTPException(status_code=401, detail="机器人令牌无效")
    from app.services.acl import visible_base_ids
    from app.services.retrieval import RetrievalService

    member = db.query(WorkspaceMember).filter(
        WorkspaceMember.workspace_id == bot.workspace_id
    ).first()
    if not member:
        raise HTTPException(status_code=404, detail="机器人未绑定工作空间成员")
    bot_owner = db.query(User).filter(User.id == member.user_id).first()
    bot_owner.current_workspace_id = bot.workspace_id
    allowed = visible_base_ids(db, bot_owner)
    base_id = allowed[0] if allowed else None
    result = RetrievalService(db).query(payload.message, base_id=base_id)
    return {"answer": result["answer"], "sources": len(result["sources"])}


# ---------- 备份与恢复 ----------

@router.post("/backups/export")
def export_backup(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    key = backup_export(db, ws_id(user), user.id)
    return {"file_key": key, "message": "备份已生成"}


@router.get("/backups")
def backups(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(BackupSnapshot).filter(BackupSnapshot.workspace_id == ws_id(user)).order_by(BackupSnapshot.id.desc()).all()
    return [{"id": r.id, "name": r.name, "file_key": r.file_key, "size": r.size, "status": r.status, "created_at": r.created_at} for r in rows]


@router.get("/backups/download")
def download_backup(
    file_key: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.storage import get_storage

    snapshot = db.query(BackupSnapshot).filter(
        BackupSnapshot.file_key == file_key,
        BackupSnapshot.workspace_id == ws_id(user),
    ).first()
    if not snapshot:
        raise HTTPException(status_code=404, detail="备份文件不存在")
    try:
        data = get_storage().load(file_key)
    except Exception:
        raise HTTPException(status_code=404, detail="备份文件已丢失")
    return Response(
        content=data,
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{snapshot.name}.json"'},
    )


@router.post("/backups/import")
def import_backup(
    file_key: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    count = backup_import(db, ws_id(user), file_key)
    return {"message": "导入完成", "documents": count}
