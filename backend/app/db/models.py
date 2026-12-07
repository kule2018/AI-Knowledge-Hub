import json
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base, relationship

from app.core.config import settings

Base = declarative_base()

try:
    from pgvector.sqlalchemy import Vector

    VECTOR_TYPE: Any = (
        Vector(settings.EMBEDDING_DIM)
        if settings.VECTOR_BACKEND == "pgvector" and not settings.is_sqlite
        else JSON()
    )
except ImportError:
    VECTOR_TYPE = JSON()


def vector_to_list(value: Any) -> list[float]:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [float(v) for v in value]
    if isinstance(value, str):
        return [float(v) for v in json.loads(value)]
    return []


def utcnow() -> datetime:
    return datetime.utcnow()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(128), default="")
    role = Column(String(32), default="member")
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    current_workspace_id = Column(Integer, nullable=True)
    preferences = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)

    department = relationship("Department", back_populates="users")


class Department(Base):
    __tablename__ = "departments"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    name = Column(String(128), nullable=False)
    parent_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_dept_ws_name"),)

    users = relationship("User", back_populates="department")


class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    acl = Column(JSON, default=list)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)

    documents = relationship("Document", back_populates="base", cascade="all, delete-orphan")


class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    file_key = Column(String(512), default="")
    file_size = Column(Integer, default=0)
    mime_type = Column(String(128), default="")
    status = Column(String(32), default="pending")
    review_status = Column(String(24), default="approved", index=True)
    reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    review_note = Column(Text, default="")
    submitted_at = Column(DateTime, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    tags = Column(JSON, default=list)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    expires_at = Column(DateTime, nullable=True)
    last_accessed_at = Column(DateTime, nullable=True)
    lifecycle_status = Column(String(24), default="active", index=True)
    version = Column(Integer, default=1)
    superseded_by = Column(Integer, nullable=True)
    error = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    base = relationship("KnowledgeBase", back_populates="documents")
    chunks = relationship("Chunk", back_populates="document", cascade="all, delete-orphan")


class Chunk(Base):
    __tablename__ = "chunks"
    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    parent_id = Column(Integer, ForeignKey("chunks.id"), nullable=True, index=True)
    seq = Column(Integer, default=0)
    level = Column(String(16), default="child")
    content = Column(Text, nullable=False)
    tokens = Column(Integer, default=0)
    page_no = Column(Integer, nullable=True)
    content_type = Column(String(16), default="text")
    bbox = Column(JSON, nullable=True)
    embedding = Column(VECTOR_TYPE, nullable=True)
    meta = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)

    document = relationship("Document", back_populates="chunks")


class WikiPage(Base):
    __tablename__ = "wiki_pages"
    id = Column(Integer, primary_key=True, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=True, index=True)
    title = Column(String(255), nullable=False)
    summary = Column(Text, default="")
    content = Column(Text, default="")
    status = Column(String(24), default="draft")
    version = Column(Integer, default=1)
    source_version = Column(Integer, default=1)
    linked_page_ids = Column(JSON, default=list)
    review_note = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class GraphNode(Base):
    __tablename__ = "graph_nodes"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    name = Column(String(255), nullable=False, index=True)
    type = Column(String(32), default="concept")
    description = Column(Text, default="")
    doc_ids = Column(JSON, default=list)
    mentions = Column(Integer, default=0)
    __table_args__ = (UniqueConstraint("name", "type", name="uq_graph_node"),)


class GraphEdge(Base):
    __tablename__ = "graph_edges"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    source_id = Column(Integer, ForeignKey("graph_nodes.id"), nullable=False, index=True)
    target_id = Column(Integer, ForeignKey("graph_nodes.id"), nullable=False, index=True)
    relation = Column(String(64), default="关联")
    weight = Column(Float, default=1.0)
    doc_ids = Column(JSON, default=list)


class AgentRun(Base):
    __tablename__ = "agent_runs"
    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(String(64), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)
    status = Column(String(24), default="running")
    message = Column(Text, default="")
    route = Column(String(32), default="")
    output = Column(JSON, default=dict)
    pending = Column(JSON, default=dict)
    error = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class Checkpoint(Base):
    __tablename__ = "checkpoints"
    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(String(64), nullable=False, index=True)
    run_id = Column(Integer, nullable=True)
    node = Column(String(64), default="")
    state = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True)
    action = Column(String(64), nullable=False, index=True)
    target_type = Column(String(64), default="")
    target_id = Column(String(64), default="")
    detail = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    version = Column(Integer, nullable=False)
    file_key = Column(String(512), default="")
    file_size = Column(Integer, default=0)
    name = Column(String(255), default="")
    note = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("doc_id", "version", name="uq_doc_version"),)


class QueryLog(Base):
    __tablename__ = "query_logs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True, index=True)
    question = Column(Text, nullable=False)
    answer_preview = Column(Text, default="")
    trace_id = Column(String(64), default="", index=True)
    latency_ms = Column(Integer, default=0)
    source_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow, index=True)


class Feedback(Base):
    __ticket_type__ = "feedback"
    __tablename__ = "feedbacks"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    query_log_id = Column(Integer, ForeignKey("query_logs.id"), nullable=True)
    trace_id = Column(String(64), default="", index=True)
    question = Column(Text, default="")
    rating = Column(Integer, default=0)
    reason = Column(Text, default="")
    correct_answer = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, index=True)
    title = Column(String(255), nullable=False)
    type = Column(String(32), default="纠错")
    priority = Column(String(16), default="normal")
    status = Column(String(24), default="open", index=True)
    source = Column(String(24), default="manual")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    query_log_id = Column(Integer, ForeignKey("query_logs.id"), nullable=True)
    feedback_id = Column(Integer, ForeignKey("feedbacks.id"), nullable=True)
    description = Column(Text, default="")
    resolution = Column(Text, default="")
    due_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, index=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class TicketComment(Base):
    __tablename__ = "ticket_comments"
    id = Column(Integer, primary_key=True, index=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class Subscription(Base):
    __tablename__ = "subscriptions"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("user_id", "base_id", name="uq_subscription"),)


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    type = Column(String(32), default="system")
    title = Column(String(255), default="")
    content = Column(Text, default="")
    link = Column(String(255), default="")
    is_read = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=utcnow, index=True)


class Category(Base):
    __tablename__ = "categories"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    name = Column(String(128), nullable=False)
    parent_id = Column(Integer, ForeignKey("categories.id"), nullable=True)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_cat_ws_name"),)


class Tag(Base):
    __tablename__ = "tags"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    name = Column(String(64), nullable=False)
    color = Column(String(16), default="#2f7cf6")
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_tag_ws_name"),)


class Favorite(Base):
    __tablename__ = "favorites"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    chunk_id = Column(Integer, nullable=True)
    title = Column(String(255), default="")
    created_at = Column(DateTime, default=utcnow)


class EvalDataset(Base):
    __tablename__ = "eval_datasets"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)


class EvalCase(Base):
    __tablename__ = "eval_cases"
    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("eval_datasets.id"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    expected_answer = Column(Text, default="")
    expected_doc_ids = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow)


class EvalRun(Base):
    __tablename__ = "eval_runs"
    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, ForeignKey("eval_datasets.id"), nullable=False, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)
    status = Column(String(24), default="running")
    total = Column(Integer, default=0)
    recall_at_k = Column(Float, default=0.0)
    mrr = Column(Float, default=0.0)
    avg_latency_ms = Column(Integer, default=0)
    details = Column(JSON, default=list)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=False, default=1, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    key_prefix = Column(String(24), nullable=False, index=True)
    key_hash = Column(String(128), nullable=False)
    scopes = Column(JSON, default=list)
    last_used_at = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    revoked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class Workspace(Base):
    __tablename__ = "workspaces"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    slug = Column(String(64), nullable=False, unique=True, index=True)
    plan = Column(String(32), default="team")
    quota_docs = Column(Integer, default=1000)
    quota_chunks = Column(Integer, default=100000)
    quota_users = Column(Integer, default=50)
    rate_limit_per_minute = Column(Integer, default=120)
    watermark_enabled = Column(Boolean, default=False)
    download_disabled = Column(Boolean, default=False)
    retention_days = Column(Integer, default=180)
    created_at = Column(DateTime, default=utcnow)


class WorkspaceMember(Base):
    __tablename__ = "workspace_members"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(32), default="member")
    status = Column(String(24), default="active")
    created_at = Column(DateTime, default=utcnow)
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_ws_member"),)


class Invitation(Base):
    __tablename__ = "invitations"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    email = Column(String(255), nullable=False)
    role = Column(String(32), default="member")
    token = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=True)
    accepted_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Connector(Base):
    __tablename__ = "connectors"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    type = Column(String(48), nullable=False)
    config = Column(JSON, default=dict)
    status = Column(String(24), default="active")
    sync_interval_minutes = Column(Integer, default=60)
    last_sync_at = Column(DateTime, nullable=True)
    next_sync_at = Column(DateTime, nullable=True)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class ConnectorLog(Base):
    __tablename__ = "connector_logs"
    id = Column(Integer, primary_key=True, index=True)
    connector_id = Column(Integer, ForeignKey("connectors.id"), nullable=False, index=True)
    status = Column(String(24), default="success")
    added = Column(Integer, default=0)
    updated = Column(Integer, default=0)
    failed = Column(Integer, default=0)
    message = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class SsoConfig(Base):
    __tablename__ = "sso_configs"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    provider = Column(String(32), default="oidc")
    client_id = Column(String(255), default="")
    client_secret = Column(String(255), default="")
    issuer = Column(String(255), default="")
    metadata_url = Column(String(255), default="")
    ldap_url = Column(String(255), default="")
    ldap_base_dn = Column(String(255), default="")
    jit_provisioning = Column(Boolean, default=True)
    enabled = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=utcnow)


class DlpRule(Base):
    __tablename__ = "dlp_rules"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    pattern = Column(Text, nullable=False)
    action = Column(String(24), default="mask")
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class ApprovalFlow(Base):
    __tablename__ = "approval_flows"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    steps = Column(JSON, default=list)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class ApprovalInstance(Base):
    __tablename__ = "approval_instances"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    flow_id = Column(Integer, ForeignKey("approval_flows.id"), nullable=True)
    current_step = Column(Integer, default=0)
    status = Column(String(24), default="running")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class ApprovalAction(Base):
    __tablename__ = "approval_actions"
    id = Column(Integer, primary_key=True, index=True)
    instance_id = Column(Integer, ForeignKey("approval_instances.id"), nullable=False, index=True)
    approver_id = Column(Integer, nullable=True)
    step = Column(Integer, default=0)
    decision = Column(String(24), default="approved")
    comment = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class RetrievalConfig(Base):
    __tablename__ = "retrieval_configs"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    config = Column(JSON, default=dict)
    version = Column(Integer, default=1)
    status = Column(String(24), default="draft")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class ConfigExperiment(Base):
    __tablename__ = "config_experiments"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    config_a_id = Column(Integer, nullable=True)
    config_b_id = Column(Integer, nullable=True)
    status = Column(String(24), default="running")
    metrics = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class UsageRecord(Base):
    __tablename__ = "usage_records"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    user_id = Column(Integer, nullable=True)
    api_key_id = Column(Integer, nullable=True)
    endpoint = Column(String(128), default="")
    tokens_in = Column(Integer, default=0)
    tokens_out = Column(Integer, default=0)
    cost = Column(Float, default=0.0)
    latency_ms = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow, index=True)


class EntitySchema(Base):
    __tablename__ = "entity_schemas"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    entity_type = Column(String(48), default="concept")
    color = Column(String(16), default="#3b82f6")
    rules = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow)


class EntityMerge(Base):
    __tablename__ = "entity_merges"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    source_ids = Column(JSON, default=list)
    target_id = Column(Integer, nullable=True)
    status = Column(String(24), default="pending")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class RelationReview(Base):
    __tablename__ = "relation_reviews"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    edge_id = Column(Integer, nullable=False, index=True)
    decision = Column(String(24), default="pending")
    reviewer_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class AgentTemplate(Base):
    __tablename__ = "agent_templates"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    description = Column(Text, default="")
    config = Column(JSON, default=dict)
    is_public = Column(Boolean, default=False)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class AgentSchedule(Base):
    __tablename__ = "agent_schedules"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    template_id = Column(Integer, ForeignKey("agent_templates.id"), nullable=False)
    cron = Column(String(64), default="0 9 * * *")
    enabled = Column(Boolean, default=True)
    last_run_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Webhook(Base):
    __tablename__ = "webhooks"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    url = Column(String(512), nullable=False)
    events = Column(JSON, default=list)
    secret = Column(String(128), default="")
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    id = Column(Integer, primary_key=True, index=True)
    webhook_id = Column(Integer, ForeignKey("webhooks.id"), nullable=False, index=True)
    event = Column(String(64), default="")
    payload = Column(JSON, default=dict)
    status = Column(String(24), default="pending")
    error = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class BotIntegration(Base):
    __tablename__ = "bot_integrations"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    provider = Column(String(32), default="wecom")
    token = Column(String(128), default="")
    config = Column(JSON, default=dict)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class BackupSnapshot(Base):
    __tablename__ = "backup_snapshots"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(255), nullable=False)
    file_key = Column(String(512), default="")
    size = Column(Integer, default=0)
    status = Column(String(24), default="created")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Conversation(Base):
    __tablename__ = "conversations"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(255), default="新对话")
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    messages = relationship("ConversationMessage", back_populates="conversation", cascade="all, delete-orphan")


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"
    id = Column(Integer, primary_key=True, index=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    sources = Column(JSON, default=list)
    pipeline = Column(JSON, default=list)
    trace_id = Column(String(64), nullable=True)
    rating = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    conversation = relationship("Conversation", back_populates="messages")


class CreationTemplate(Base):
    __tablename__ = "creation_templates"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(32), default="faq")
    prompt = Column(Text, default="")
    enabled = Column(Boolean, default=True)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class CreationOutput(Base):
    __tablename__ = "creation_outputs"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    template_id = Column(Integer, ForeignKey("creation_templates.id"), nullable=True)
    title = Column(String(255), default="")
    content = Column(Text, default="")
    base_id = Column(Integer, nullable=True)
    doc_ids = Column(JSON, default=list)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class LearningPath(Base):
    __tablename__ = "learning_paths"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, default="")
    role = Column(String(64), default="")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class LearningStep(Base):
    __tablename__ = "learning_steps"
    id = Column(Integer, primary_key=True, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    title = Column(String(255), default="")
    doc_id = Column(Integer, nullable=True)
    chunk_id = Column(Integer, nullable=True)
    seq = Column(Integer, default=0)
    note = Column(Text, default="")


class LearningProgress(Base):
    __tablename__ = "learning_progress"
    id = Column(Integer, primary_key=True, index=True)
    path_id = Column(Integer, ForeignKey("learning_paths.id"), nullable=False, index=True)
    step_id = Column(Integer, ForeignKey("learning_steps.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    completed = Column(Boolean, default=False)
    completed_at = Column(DateTime, nullable=True)


class BaseTemplate(Base):
    __tablename__ = "base_templates"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(64), default="通用")
    description = Column(Text, default="")
    categories = Column(JSON, default=list)
    tags = Column(JSON, default=list)
    config = Column(JSON, default=dict)
    is_builtin = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=False)
    revoked = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class TokenBlacklist(Base):
    __tablename__ = "token_blacklist"
    id = Column(Integer, primary_key=True, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=utcnow)


class SecretRef(Base):
    __tablename__ = "secret_refs"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    value_encrypted = Column(Text, default="")
    provider = Column(String(32), default="env")
    updated_by = Column(Integer, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class ContentScan(Base):
    __tablename__ = "content_scans"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    doc_id = Column(Integer, nullable=True, index=True)
    target_type = Column(String(32), default="document")
    status = Column(String(24), default="clean")
    findings = Column(JSON, default=list)
    scanner = Column(String(64), default="builtin")
    created_at = Column(DateTime, default=utcnow)


class BillingSubscription(Base):
    __tablename__ = "billing_subscriptions"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    plan = Column(String(32), default="team")
    status = Column(String(24), default="active")
    seat_count = Column(Integer, default=1)
    amount_cents = Column(Integer, default=0)
    currency = Column(String(8), default="CNY")
    current_period_start = Column(DateTime, nullable=True)
    current_period_end = Column(DateTime, nullable=True)
    cancel_at_period_end = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    order_no = Column(String(64), nullable=False, unique=True, index=True)
    plan = Column(String(32), default="team")
    amount_cents = Column(Integer, default=0)
    currency = Column(String(8), default="CNY")
    status = Column(String(24), default="pending")
    paid_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False, index=True)
    invoice_no = Column(String(64), nullable=False, unique=True, index=True)
    amount_cents = Column(Integer, default=0)
    status = Column(String(24), default="issued")
    issued_at = Column(DateTime, default=utcnow)


class UserGroup(Base):
    __tablename__ = "user_groups"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class UserGroupMember(Base):
    __tablename__ = "user_group_members"
    id = Column(Integer, primary_key=True, index=True)
    group_id = Column(Integer, ForeignKey("user_groups.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)


class AlertRule(Base):
    __tablename__ = "alert_rules"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    metric = Column(String(64), nullable=False)
    operator = Column(String(8), default=">")
    threshold = Column(Float, default=0)
    window_minutes = Column(Integer, default=5)
    channels = Column(JSON, default=list)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class AlertEvent(Base):
    __tablename__ = "alert_events"
    id = Column(Integer, primary_key=True, index=True)
    rule_id = Column(Integer, ForeignKey("alert_rules.id"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    value = Column(Float, default=0)
    message = Column(Text, default="")
    status = Column(String(24), default="fired")
    created_at = Column(DateTime, default=utcnow)


class QueryCache(Base):
    __tablename__ = "query_cache"
    id = Column(Integer, primary_key=True, index=True)
    question_hash = Column(String(64), nullable=False, unique=True, index=True)
    question = Column(Text, default="")
    answer = Column(Text, default="")
    sources = Column(JSON, default=list)
    hits = Column(Integer, default=0)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class FeatureFlag(Base):
    __tablename__ = "feature_flags"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    key = Column(String(128), nullable=False, index=True)
    enabled = Column(Boolean, default=False)
    rollout_percentage = Column(Integer, default=0)
    user_ids = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow)


class DataDeletionRequest(Base):
    __tablename__ = "data_deletion_requests"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    reason = Column(Text, default="")
    status = Column(String(24), default="pending")
    processed_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    completed_at = Column(DateTime, nullable=True)


class PublicPortal(Base):
    __tablename__ = "public_portals"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    slug = Column(String(64), nullable=False, unique=True, index=True)
    name = Column(String(255), nullable=False)
    base_ids = Column(JSON, default=list)
    domain = Column(String(255), default="")
    branding = Column(JSON, default=dict)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)


class DocComment(Base):
    __tablename__ = "doc_comments"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    quote = Column(Text, default="")
    mentions = Column(JSON, default=list)
    resolved = Column(Boolean, default=False)
    parent_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class PermissionRequest(Base):
    __tablename__ = "permission_requests"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=True, index=True)
    doc_id = Column(Integer, nullable=True)
    reason = Column(Text, default="")
    status = Column(String(24), default="pending")
    reviewed_by = Column(Integer, nullable=True)
    review_note = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    reviewed_at = Column(DateTime, nullable=True)


class QueryShare(Base):
    __tablename__ = "query_shares"
    id = Column(Integer, primary_key=True, index=True)
    token = Column(String(64), nullable=False, unique=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    question = Column(Text, default="")
    answer = Column(Text, default="")
    sources = Column(JSON, default=list)
    expires_at = Column(DateTime, nullable=True)
    views = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)


class SearchHistory(Base):
    __tablename__ = "search_history"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    query = Column(String(255), nullable=False)
    result_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=utcnow)


class SearchHot(Base):
    __tablename__ = "search_hot"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    query = Column(String(255), nullable=False)
    count = Column(Integer, default=1)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class TeamSpace(Base):
    __tablename__ = "team_spaces"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    description = Column(Text, default="")
    owner_id = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class TeamMember(Base):
    __tablename__ = "team_members"
    id = Column(Integer, primary_key=True, index=True)
    team_id = Column(Integer, ForeignKey("team_spaces.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    role = Column(String(24), default="member")


class KnowledgeShare(Base):
    __tablename__ = "knowledge_shares"
    id = Column(Integer, primary_key=True, index=True)
    base_id = Column(Integer, ForeignKey("knowledge_bases.id"), nullable=False, index=True)
    from_team_id = Column(Integer, ForeignKey("team_spaces.id"), nullable=True)
    to_team_id = Column(Integer, ForeignKey("team_spaces.id"), nullable=True)
    permission = Column(String(24), default="read")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class TenantHealth(Base):
    __tablename__ = "tenant_health"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    period = Column(String(16), default="")
    score = Column(Integer, default=0)
    active_users = Column(Integer, default=0)
    queries = Column(Integer, default=0)
    docs_added = Column(Integer, default=0)
    feedback_avg = Column(Float, default=0)
    risk = Column(String(24), default="low")
    detail = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class UsageReport(Base):
    __tablename__ = "usage_reports"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    period = Column(String(16), default="")
    content = Column(Text, default="")
    metrics = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)


class QualityAudit(Base):
    __tablename__ = "quality_audits"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    auditor_id = Column(Integer, nullable=True)
    score = Column(Integer, default=0)
    result = Column(String(24), default="pending")
    issues = Column(JSON, default=list)
    note = Column(Text, default="")
    audited_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class OnboardingTask(Base):
    __tablename__ = "onboarding_tasks"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    key = Column(String(64), nullable=False)
    title = Column(String(255), default="")
    description = Column(Text, default="")
    target_url = Column(String(255), default="")
    completed = Column(Boolean, default=False)
    completed_by = Column(Integer, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class AnswerCandidate(Base):
    __tablename__ = "answer_candidates"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    question = Column(Text, default="")
    content = Column(Text, default="")
    source = Column(String(64), default="rag")
    score = Column(Float, default=0)
    selected = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)


class TableData(Base):
    __tablename__ = "table_data"
    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    chunk_id = Column(Integer, ForeignKey("chunks.id"), nullable=True, index=True)
    base_id = Column(Integer, nullable=True)
    workspace_id = Column(Integer, nullable=True, index=True)
    name = Column(String(255), default="")
    headers = Column(JSON, default=list)
    rows = Column(JSON, default=list)
    page_no = Column(Integer, nullable=True)
    sheet_name = Column(String(128), default="")
    confidence = Column(Float, default=1.0)
    created_at = Column(DateTime, default=utcnow)


class ImageAsset(Base):
    __tablename__ = "image_assets"
    id = Column(Integer, primary_key=True, index=True)
    doc_id = Column(Integer, ForeignKey("documents.id"), nullable=True, index=True)
    chunk_id = Column(Integer, ForeignKey("chunks.id"), nullable=True, index=True)
    workspace_id = Column(Integer, nullable=True, index=True)
    file_key = Column(String(512), default="")
    page_no = Column(Integer, nullable=True)
    bbox = Column(JSON, default=dict)
    text = Column(Text, default="")
    confidence = Column(Float, default=0)
    width = Column(Integer, nullable=True)
    height = Column(Integer, nullable=True)
    source = Column(String(32), default="upload")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class MultimodalQuery(Base):
    __tablename__ = "multimodal_queries"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    question = Column(Text, default="")
    answer = Column(Text, default="")
    image_keys = Column(JSON, default=list)
    table_ids = Column(JSON, default=list)
    regions = Column(JSON, default=list)
    confidence = Column(Float, default=0)
    created_at = Column(DateTime, default=utcnow)


class AiModelConfig(Base):
    __tablename__ = "ai_model_configs"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False)
    provider = Column(String(32), default="openai")
    base_url = Column(String(512), default="")
    api_key_encrypted = Column(Text, default="")
    model = Column(String(128), default="")
    purpose = Column(String(32), default="chat")
    is_default = Column(Boolean, default=False)
    enabled = Column(Boolean, default=True)
    max_tokens = Column(Integer, default=2048)
    temperature = Column(Float, default=0.2)
    capabilities = Column(JSON, default=list)
    extra = Column(JSON, default=dict)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    key = Column(String(128), nullable=False, index=True)
    name = Column(String(255), default="")
    category = Column(String(64), default="general")
    system_prompt = Column(Text, default="")
    user_prompt = Column(Text, default="")
    variables = Column(JSON, default=list)
    version = Column(Integer, default=1)
    status = Column(String(24), default="draft")
    is_active = Column(Boolean, default=False)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class FunctionTool(Base):
    __tablename__ = "function_tools"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=True, index=True)
    name = Column(String(128), nullable=False, index=True)
    description = Column(Text, default="")
    source = Column(String(32), default="http")
    endpoint = Column(String(512), default="")
    method = Column(String(16), default="POST")
    headers = Column(JSON, default=dict)
    parameters = Column(JSON, default=dict)
    requires_approval = Column(Boolean, default=False)
    enabled = Column(Boolean, default=True)
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class McpServer(Base):
    __tablename__ = "mcp_servers"
    id = Column(Integer, primary_key=True, index=True)
    workspace_id = Column(Integer, ForeignKey("workspaces.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    url = Column(String(512), default="")
    transport = Column(String(16), default="http")
    auth_token_encrypted = Column(Text, default="")
    status = Column(String(24), default="disconnected")
    enabled = Column(Boolean, default=True)
    last_sync_at = Column(DateTime, nullable=True)
    error = Column(Text, default="")
    created_by = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=utcnow)


class McpTool(Base):
    __tablename__ = "mcp_tools"
    id = Column(Integer, primary_key=True, index=True)
    server_id = Column(Integer, ForeignKey("mcp_servers.id"), nullable=False, index=True)
    name = Column(String(128), nullable=False)
    description = Column(Text, default="")
    input_schema = Column(JSON, default=dict)
    enabled = Column(Boolean, default=True)
    created_at = Column(DateTime, default=utcnow)
