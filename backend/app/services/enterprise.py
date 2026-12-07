import io
import json
import re
import secrets
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import (
    AgentSchedule, AgentTemplate, ApiKey, ApprovalFlow, ApprovalInstance,
    BackupSnapshot, BotIntegration, ConfigExperiment, Connector, ConnectorLog,
    DlpRule, Document, DocumentVersion, EntityMerge, EntitySchema, Invitation,
    KnowledgeBase, Notification, QueryLog, RelationReview, RetrievalConfig,
    SsoConfig, UsageRecord, User, Webhook, WebhookDelivery, Workspace,
    WorkspaceMember,
)
from app.services.audit import log
from app.services.ingestion import process_document
from app.services.storage import get_storage, make_object_key

_rate_buckets: dict[str, tuple[int, float]] = {}
_lock = threading.Lock()


def ws_id(user: User) -> int:
    return user.current_workspace_id or 1


def is_member(db: Session, workspace_id: int, user_id: int) -> bool:
    return (
        db.query(WorkspaceMember)
        .filter(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
            WorkspaceMember.status == "active",
        )
        .first()
        is not None
    )


def check_quota(db: Session, workspace_id: int, model, limit_field: str = "quota_docs") -> bool:
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if not workspace:
        return False
    limit = getattr(workspace, limit_field, 0)
    if model is KnowledgeBase:
        used = db.query(KnowledgeBase).filter(KnowledgeBase.workspace_id == workspace_id).count()
    elif model is User:
        used = db.query(WorkspaceMember).filter(WorkspaceMember.workspace_id == workspace_id).count()
    else:
        used = 0
    return used < limit


def create_invitation(db: Session, workspace_id: int, email: str, role: str, days: int = 7) -> Invitation:
    item = Invitation(
        workspace_id=workspace_id,
        email=email,
        role=role,
        token=secrets.token_urlsafe(24),
        expires_at=datetime.utcnow() + timedelta(days=days),
    )
    db.add(item)
    db.flush()
    return item


def accept_invitation(db: Session, token: str, user: User) -> WorkspaceMember:
    invite = db.query(Invitation).filter(Invitation.token == token).first()
    if not invite or invite.accepted_by or (invite.expires_at and invite.expires_at < datetime.utcnow()):
        raise ValueError("邀请链接无效或已过期")
    member = (
        db.query(WorkspaceMember)
        .filter(WorkspaceMember.workspace_id == invite.workspace_id, WorkspaceMember.user_id == user.id)
        .first()
    )
    if not member:
        member = WorkspaceMember(
            workspace_id=invite.workspace_id, user_id=user.id, role=invite.role
        )
        db.add(member)
    member.status = "active"
    invite.accepted_by = user.id
    user.current_workspace_id = invite.workspace_id
    db.commit()
    return member


def _text_from_response(response: httpx.Response) -> str:
    content_type = response.headers.get("content-type", "")
    if "json" in content_type:
        try:
            return json.dumps(response.json(), ensure_ascii=False, indent=2)
        except Exception:
            pass
    return response.text


def sync_connector(db: Session, connector_id: int) -> ConnectorLog:
    connector = db.query(Connector).filter(Connector.id == connector_id).first()
    if not connector:
        raise ValueError("连接器不存在")
    config = connector.config or {}
    base_id = config.get("base_id")
    if not base_id:
        base = (
            db.query(KnowledgeBase)
            .filter(KnowledgeBase.workspace_id == connector.workspace_id)
            .first()
        )
        base_id = base.id if base else None
    if not base_id:
        raise ValueError("连接器未绑定知识库")
    added = updated = failed = 0
    message = ""
    documents: list[tuple[str, bytes, str]] = []
    kind = connector.type.lower()
    try:
        if kind == "web":
            url = config.get("url", "")
            if not url:
                raise ValueError("缺少 url 配置")
            response = httpx.get(url, timeout=30)
            response.raise_for_status()
            name = config.get("name") or re.sub(r"\W+", "_", url)[:60] + ".txt"
            documents.append((name, _text_from_response(response).encode("utf-8"), "text/plain"))
        elif kind == "local":
            from pathlib import Path

            folder = Path(config.get("path", ""))
            for path in folder.glob(config.get("pattern", "*.md")):
                documents.append((path.name, path.read_bytes(), "text/markdown"))
        elif kind == "s3":
            from app.services.storage import MinioStorage

            storage = MinioStorage()
            prefix = config.get("prefix", "connectors/")
            objects = storage.client.list_objects(settings.MINIO_BUCKET, prefix=prefix, recursive=True)
            for obj in objects:
                if obj.object_name.endswith("/"):
                    continue
                data = storage.load(obj.object_name)
                documents.append((obj.object_name.split("/")[-1], data, "application/octet-stream"))
        else:
            message = f"{connector.type} 连接器已记录同步请求；配置访问令牌后可拉取真实数据"
    except Exception as exc:
        failed += 1
        message = str(exc)[:300]

    for name, data, _mime in documents:
        existing = (
            db.query(Document)
            .filter(Document.base_id == base_id, Document.name == name)
            .first()
        )
        if existing:
            db.add(
                DocumentVersion(
                    doc_id=existing.id, version=existing.version,
                    file_key=existing.file_key, file_size=existing.file_size,
                    name=existing.name, note="连接器增量同步归档",
                )
            )
            key = make_object_key(base_id, name)
            get_storage().save(key, data)
            existing.file_key = key
            existing.file_size = len(data)
            existing.version += 1
            existing.review_status = "approved" if not settings.REQUIRE_DOC_REVIEW else "pending"
            existing.status = "pending_review" if settings.REQUIRE_DOC_REVIEW else "pending"
            existing.owner_id = connector.created_by
            updated += 1
            if existing.status == "pending":
                process_document(db, existing.id)
        else:
            key = make_object_key(base_id, name)
            get_storage().save(key, data)
            doc = Document(
                workspace_id=connector.workspace_id,
                base_id=base_id, name=name, file_key=key,
                file_size=len(data), status="pending",
                review_status="pending" if settings.REQUIRE_DOC_REVIEW else "approved",
                owner_id=connector.created_by,
            )
            db.add(doc)
            db.flush()
            added += 1
            if doc.review_status == "approved":
                process_document(db, doc.id)

    connector.last_sync_at = datetime.utcnow()
    connector.next_sync_at = datetime.utcnow() + timedelta(minutes=connector.sync_interval_minutes)
    db.commit()
    entry = ConnectorLog(
        connector_id=connector.id, status="success" if not failed else "partial",
        added=added, updated=updated, failed=failed, message=message,
    )
    db.add(entry)
    db.commit()
    return entry


def _cron_matches(cron: str, now: datetime) -> bool:
    parts = (cron or "").split()
    if len(parts) < 2:
        return False
    minute, hour = parts[0], parts[1]

    def matches(expr: str, value: int) -> bool:
        if expr == "*":
            return True
        for chunk in expr.split(","):
            if "/" in chunk:
                chunk = chunk.split("/", 1)[1]
                if chunk == "*":
                    return True
            if "-" in chunk:
                start, end = chunk.split("-", 1)
                if start.isdigit() and end.isdigit() and int(start) <= value <= int(end):
                    return True
            elif chunk.isdigit() and int(chunk) == value:
                return True
        return False

    return matches(minute, now.minute) and matches(hour, now.hour)


def scheduler_tick(db: Session) -> None:
    now = datetime.utcnow()
    for connector in db.query(Connector).filter(Connector.status == "active").all():
        if not connector.next_sync_at or connector.next_sync_at <= now:
            try:
                sync_connector(db, connector.id)
            except Exception:
                pass
    for doc in db.query(Document).filter(Document.lifecycle_status == "active").all():
        if doc.expires_at and doc.expires_at <= now:
            doc.lifecycle_status = "expired"
            if doc.owner_id:
                db.add(
                    Notification(
                        workspace_id=doc.workspace_id or 1, user_id=doc.owner_id,
                        type="lifecycle", title="知识文档已过期",
                        content=f"{doc.name} 已达到有效期，请复核或归档", link="/knowledge",
                    )
                )
    db.commit()
    for workspace in db.query(Workspace).all():
        if not workspace.retention_days or workspace.retention_days < 1:
            continue
        cutoff = now - timedelta(days=workspace.retention_days)
        stale = (
            db.query(Document)
            .filter(
                Document.workspace_id == workspace.id,
                Document.lifecycle_status != "archived",
                Document.created_at <= cutoff,
            )
            .all()
        )
        for doc in stale:
            doc.lifecycle_status = "archived"
            if doc.owner_id:
                db.add(
                    Notification(
                        workspace_id=workspace.id, user_id=doc.owner_id,
                        type="retention", title="文档已按保留策略归档",
                        content=f"{doc.name} 超过 {workspace.retention_days} 天保留期，已自动归档",
                        link="/lifecycle",
                    )
                )
    db.commit()
    for schedule in db.query(AgentSchedule).filter(AgentSchedule.enabled.is_(True)).all():
        if not _cron_matches(schedule.cron, now):
            continue
        if schedule.last_run_at and schedule.last_run_at.date() == now.date():
            continue
        template = db.query(AgentTemplate).filter(AgentTemplate.id == schedule.template_id).first()
        if not template:
            continue
        schedule.last_run_at = now
        member = (
            db.query(WorkspaceMember)
            .filter(WorkspaceMember.workspace_id == schedule.workspace_id)
            .first()
        )
        if member:
            db.add(
                Notification(
                    workspace_id=schedule.workspace_id, user_id=member.user_id,
                    type="agent", title="定时 Agent 已触发",
                    content=f"模板 {template.name} 已按计划运行", link="/agent",
                )
            )
    db.commit()


def flush_webhook_deliveries(db: Session) -> None:
    pending = (
        db.query(WebhookDelivery)
        .filter(WebhookDelivery.status.in_(["queued", "pending", "failed"]))
        .limit(50)
        .all()
    )
    for delivery in pending:
        hook = db.query(Webhook).filter(Webhook.id == delivery.webhook_id).first()
        if not hook or not hook.enabled:
            delivery.status = "skipped"
            continue
        try:
            response = httpx.post(
                hook.url,
                json={"event": delivery.event, "payload": delivery.payload, "delivery_id": delivery.id},
                timeout=10,
            )
            response.raise_for_status()
            delivery.status = "delivered"
        except Exception as exc:
            delivery.status = "failed"
            delivery.error = str(exc)[:300]
    db.commit()


def dlp_check(db: Session, workspace_id: int, text: str) -> tuple[str, bool]:
    masked = text
    blocked = False
    for rule in db.query(DlpRule).filter(
        DlpRule.workspace_id == workspace_id, DlpRule.enabled.is_(True)
    ).all():
        if not rule.pattern:
            continue
        try:
            if rule.action == "block" and re.search(rule.pattern, masked):
                blocked = True
            elif rule.action == "mask":
                masked = re.sub(rule.pattern, "***", masked)
        except re.error:
            continue
    return masked, blocked


def rate_limit_allowed(workspace_id: int, identity: str, limit: int) -> bool:
    key = f"{workspace_id}:{identity}"
    now = time.time()
    with _lock:
        count, start = _rate_buckets.get(key, (0, now))
        if now - start >= 60:
            count, start = 0, now
        if count >= limit:
            return False
        _rate_buckets[key] = (count + 1, start)
        return True


def record_usage(
    db: Session, workspace_id: int, user_id: int | None, endpoint: str,
    tokens_in: int, tokens_out: int, latency_ms: int, api_key_id: int | None = None,
) -> UsageRecord:
    cost = round((tokens_in + tokens_out) / 1000 * 0.002, 6)
    row = UsageRecord(
        workspace_id=workspace_id, user_id=user_id, api_key_id=api_key_id,
        endpoint=endpoint, tokens_in=tokens_in, tokens_out=tokens_out,
        cost=cost, latency_ms=latency_ms,
    )
    db.add(row)
    db.commit()
    return row


def dispatch_webhook(db: Session, workspace_id: int, event: str, payload: dict) -> None:
    hooks = db.query(Webhook).filter(
        Webhook.workspace_id == workspace_id, Webhook.enabled.is_(True)
    ).all()
    for hook in hooks:
        if hook.events and event not in hook.events:
            continue
        db.add(
            WebhookDelivery(
                webhook_id=hook.id, event=event, payload=payload, status="queued"
            )
        )
    db.commit()


def sso_authorize_url(config: SsoConfig, redirect_uri: str) -> str:
    params = {
        "response_type": "code",
        "client_id": config.client_id,
        "redirect_uri": redirect_uri,
        "scope": "openid email profile",
    }
    endpoint = f"{config.issuer.rstrip('/')}/authorize" if config.issuer else "/oauth/authorize"
    return endpoint + "?" + urlencode(params)


def backup_export(db: Session, workspace_id: int, user_id: int | None) -> str:
    payload = {
        "version": 1,
        "exported_at": datetime.utcnow().isoformat(),
        "bases": [
            {
                "name": base.name,
                "description": base.description,
                "documents": [
                    {
                        "name": doc.name,
                        "content": chunk.content,
                        "tags": doc.tags or [],
                    }
                    for doc in base.documents
                    for chunk in doc.chunks
                    if chunk.level == "parent"
                ],
            }
            for base in db.query(KnowledgeBase)
            .filter(KnowledgeBase.workspace_id == workspace_id)
            .all()
        ],
    }
    key = f"backups/ws{workspace_id}/{secrets.token_hex(6)}.json"
    get_storage().save(key, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
    snapshot = BackupSnapshot(
        workspace_id=workspace_id,
        name=f"backup-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}",
        file_key=key,
        size=len(json.dumps(payload, ensure_ascii=False).encode("utf-8")),
        created_by=user_id,
    )
    db.add(snapshot)
    db.commit()
    return key


def backup_import(db: Session, workspace_id: int, file_key: str) -> int:
    data = json.loads(get_storage().load(file_key).decode("utf-8"))
    count = 0
    for base_data in data.get("bases", []):
        base = (
            db.query(KnowledgeBase)
            .filter(KnowledgeBase.workspace_id == workspace_id, KnowledgeBase.name == base_data["name"])
            .first()
        )
        if not base:
            base = KnowledgeBase(
                workspace_id=workspace_id, name=base_data["name"],
                description=base_data.get("description", ""),
            )
            db.add(base)
            db.flush()
        for doc_data in base_data.get("documents", []):
            if db.query(Document).filter(Document.base_id == base.id, Document.name == doc_data["name"]).first():
                continue
            key = make_object_key(base.id, doc_data["name"])
            get_storage().save(key, doc_data.get("content", "").encode("utf-8"))
            doc = Document(
                workspace_id=workspace_id, base_id=base.id, name=doc_data["name"],
                file_key=key, file_size=len(doc_data.get("content", "")),
                status="pending_review", review_status="pending", tags=doc_data.get("tags", []),
            )
            db.add(doc)
            count += 1
    db.commit()
    return count
