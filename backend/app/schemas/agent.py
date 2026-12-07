from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.schemas.common import ORMModel


class AgentRunIn(BaseModel):
    message: str
    base_id: int | None = None
    thread_id: str | None = None
    hitl: bool = True


class AgentRunOut(ORMModel):
    id: int
    thread_id: str
    status: str
    message: str
    route: str = ""
    output: dict[str, Any] = {}
    pending: dict[str, Any] = {}
    error: str = ""
    created_at: datetime
    updated_at: datetime


class ApprovalIn(BaseModel):
    approved: bool
    comment: str = ""


class ToolOut(BaseModel):
    name: str
    description: str
    source: str = "builtin"
    requires_approval: bool = False


class ToolCreateIn(BaseModel):
    name: str
    description: str = ""
    endpoint: str = ""
    requires_approval: bool = False
