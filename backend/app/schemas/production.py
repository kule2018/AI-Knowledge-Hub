from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class SecretIn(BaseModel):
    name: str = Field(min_length=1)
    value: str = Field(min_length=1)


class ContentScanOut(ORMModel):
    id: int
    workspace_id: int | None = None
    doc_id: int | None = None
    target_type: str
    status: str
    findings: list[dict[str, Any]] = []
    scanner: str
    created_at: datetime | None = None


class UserGroupIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    user_ids: list[int] = []


class BillingCheckoutIn(BaseModel):
    plan: str = "team"
    period: str = "monthly"


class SubscriptionOut(ORMModel):
    id: int
    workspace_id: int
    plan: str
    status: str
    seat_count: int
    amount_cents: int
    currency: str
    current_period_start: datetime | None = None
    current_period_end: datetime | None = None
    cancel_at_period_end: bool
    created_at: datetime | None = None


class AlertRuleIn(BaseModel):
    name: str = Field(min_length=1)
    metric: str = "query_errors"
    operator: str = ">"
    threshold: float = 0
    window_minutes: int = 5
    channels: list[str] = []
    enabled: bool = True


class FeatureFlagIn(BaseModel):
    key: str = Field(min_length=1)
    enabled: bool = False
    rollout_percentage: int = Field(default=0, ge=0, le=100)
    user_ids: list[int] = []


class DataDeletionIn(BaseModel):
    reason: str = ""


class RefreshIn(BaseModel):
    refresh_token: str


class LogoutIn(BaseModel):
    access_token: str
    refresh_token: str = ""
