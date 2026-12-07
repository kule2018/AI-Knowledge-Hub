from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    parent_id: int | None = None
    description: str = ""


class DepartmentOut(ORMModel):
    id: int
    name: str
    parent_id: int | None
    description: str = ""


class UserAdminOut(ORMModel):
    id: int
    email: str
    display_name: str | None
    role: str
    department_id: int | None
    is_active: bool
    created_at: datetime


class UserUpdateIn(BaseModel):
    role: str | None = None
    department_id: int | None = None
    is_active: bool | None = None


class ACLUpdateIn(BaseModel):
    acl: list[str]


class QueryLogOut(ORMModel):
    id: int
    user_id: int | None
    base_id: int | None
    question: str
    answer_preview: str = ""
    trace_id: str = ""
    latency_ms: int
    source_count: int
    created_at: datetime


class FeedbackIn(BaseModel):
    trace_id: str = ""
    question: str
    rating: int = Field(ge=1, le=5)
    reason: str = ""
    correct_answer: str = ""
    create_ticket: bool = False
    base_id: int | None = None


class FeedbackOut(ORMModel):
    id: int
    user_id: int | None
    query_log_id: int | None
    trace_id: str
    question: str
    rating: int
    reason: str = ""
    correct_answer: str = ""
    created_at: datetime


class TicketCreateIn(BaseModel):
    title: str = Field(min_length=1)
    type: str = "纠错"
    priority: str = "normal"
    base_id: int | None = None
    doc_id: int | None = None
    description: str = ""


class TicketUpdateIn(BaseModel):
    status: str | None = None
    priority: str | None = None
    assignee_id: int | None = None
    resolution: str | None = None
    due_at: datetime | None = None


class TicketOut(ORMModel):
    id: int
    code: str
    title: str
    type: str
    priority: str
    status: str
    source: str
    user_id: int | None
    assignee_id: int | None
    base_id: int | None
    doc_id: int | None
    description: str = ""
    resolution: str = ""
    created_at: datetime
    updated_at: datetime


class TicketCommentIn(BaseModel):
    content: str = Field(min_length=1)


class TicketCommentOut(ORMModel):
    id: int
    ticket_id: int
    user_id: int | None
    content: str
    created_at: datetime


class SubscriptionOut(ORMModel):
    id: int
    user_id: int
    base_id: int
    created_at: datetime


class NotificationOut(ORMModel):
    id: int
    user_id: int
    type: str
    title: str
    content: str = ""
    link: str = ""
    is_read: bool
    created_at: datetime


class DocumentVersionOut(ORMModel):
    id: int
    doc_id: int
    version: int
    file_size: int
    name: str
    note: str = ""
    created_at: datetime
