from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class WorkspaceIn(BaseModel):
    name: str = Field(min_length=1)
    slug: str = Field(min_length=1)
    plan: str = "team"
    quota_docs: int = 1000
    quota_users: int = 50
    rate_limit_per_minute: int = 120
    watermark_enabled: bool = False
    download_disabled: bool = False
    retention_days: int = 180


class WorkspaceOut(ORMModel):
    id: int
    name: str
    slug: str
    plan: str
    quota_docs: int
    quota_users: int
    rate_limit_per_minute: int
    watermark_enabled: bool
    download_disabled: bool
    retention_days: int


class MemberIn(BaseModel):
    email: str
    role: str = "member"


class MemberOut(ORMModel):
    id: int
    workspace_id: int
    user_id: int
    role: str
    status: str


class InvitationIn(BaseModel):
    email: str
    role: str = "member"
    expires_days: int = 7


class InvitationOut(ORMModel):
    id: int
    workspace_id: int
    email: str
    role: str
    token: str
    expires_at: datetime | None
    accepted_by: int | None


class AcceptInviteIn(BaseModel):
    token: str


class ConnectorIn(BaseModel):
    name: str
    type: str
    config: dict[str, Any] = Field(default_factory=dict)
    sync_interval_minutes: int = 60


class ConnectorOut(ORMModel):
    id: int
    workspace_id: int
    name: str
    type: str
    config: dict[str, Any]
    status: str
    sync_interval_minutes: int
    last_sync_at: datetime | None
    next_sync_at: datetime | None


class SsoIn(BaseModel):
    provider: str = "oidc"
    client_id: str = ""
    client_secret: str = ""
    issuer: str = ""
    metadata_url: str = ""
    ldap_url: str = ""
    ldap_base_dn: str = ""
    jit_provisioning: bool = True
    enabled: bool = False


class ScimUserIn(BaseModel):
    email: str
    display_name: str = ""
    role: str = "member"


class DlpRuleIn(BaseModel):
    name: str
    pattern: str
    action: str = "mask"
    enabled: bool = True


class LifecycleIn(BaseModel):
    owner_id: int | None = None
    expires_at: datetime | None = None
    lifecycle_status: str = "active"


class ApprovalFlowIn(BaseModel):
    name: str
    steps: list[dict[str, Any]] = Field(default_factory=list)
    enabled: bool = True


class ConfigIn(BaseModel):
    name: str
    config: dict[str, Any] = Field(default_factory=dict)


class ExperimentIn(BaseModel):
    name: str
    config_a_id: int
    config_b_id: int


class EntitySchemaIn(BaseModel):
    name: str
    entity_type: str = "concept"
    color: str = "#3b82f6"
    rules: list[str] = Field(default_factory=list)


class EntityMergeIn(BaseModel):
    source_ids: list[int]
    target_id: int


class RelationReviewIn(BaseModel):
    edge_id: int
    decision: str


class AgentTemplateIn(BaseModel):
    name: str
    description: str = ""
    config: dict[str, Any] = Field(default_factory=dict)
    is_public: bool = False


class AgentScheduleIn(BaseModel):
    template_id: int
    cron: str = "0 9 * * *"
    enabled: bool = True


class WebhookIn(BaseModel):
    url: str
    events: list[str] = Field(default_factory=list)
    secret: str = ""
    enabled: bool = True


class BotIn(BaseModel):
    provider: str = "wecom"
    token: str = ""
    config: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True


class BotMessageIn(BaseModel):
    message: str
    token: str = ""
    user: str = ""


class RestoreIn(BaseModel):
    file_key: str
