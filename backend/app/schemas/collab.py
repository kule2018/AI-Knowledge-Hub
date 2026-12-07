from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CommentIn(BaseModel):
    content: str = Field(min_length=1)
    quote: str = ""
    mentions: list[int] = []
    parent_id: int | None = None


class CommentOut(ORMModel):
    id: int
    workspace_id: int | None = None
    doc_id: int
    user_id: int
    content: str
    quote: str
    mentions: list[int] = []
    resolved: bool
    parent_id: int | None = None
    created_at: datetime | None = None


class PermissionRequestIn(BaseModel):
    base_id: int | None = None
    doc_id: int | None = None
    reason: str = ""


class PermissionDecisionIn(BaseModel):
    approved: bool
    note: str = ""


class QueryShareIn(BaseModel):
    question: str
    answer: str
    sources: list[dict[str, Any]] = []
    ttl_hours: int = 168


class SearchEventIn(BaseModel):
    query: str
    result_count: int = 0


class TeamSpaceIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    owner_id: int | None = None


class TeamMemberIn(BaseModel):
    user_ids: list[int] = []


class KnowledgeShareIn(BaseModel):
    base_id: int
    from_team_id: int | None = None
    to_team_id: int | None = None
    permission: str = "read"


class QualityAuditIn(BaseModel):
    score: int = Field(default=0, ge=0, le=100)
    result: str = "passed"
    issues: list[str] = []
    note: str = ""


class AnswerCandidateIn(BaseModel):
    question: str
    content: str
    source: str = "manual"
    score: float = 0


class OnboardingIn(BaseModel):
    key: str
    title: str = ""
    description: str = ""
    target_url: str = ""
