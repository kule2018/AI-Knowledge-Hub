from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CategoryIn(BaseModel):
    name: str = Field(min_length=1)
    parent_id: int | None = None
    description: str = ""


class CategoryOut(ORMModel):
    id: int
    name: str
    parent_id: int | None
    description: str = ""


class TagIn(BaseModel):
    name: str = Field(min_length=1)
    color: str = "#2f7cf6"


class TagOut(ORMModel):
    id: int
    name: str
    color: str


class DocumentMetaIn(BaseModel):
    tags: list[str] | None = None
    category_id: int | None = None


class SearchIn(BaseModel):
    query: str = Field(min_length=1)
    base_id: int | None = None
    tags: list[str] = Field(default_factory=list)
    category_id: int | None = None
    top_k: int = Field(default=10, ge=1, le=50)


class SearchHit(BaseModel):
    chunk_id: int
    doc_id: int
    doc_name: str
    base_id: int
    score: float
    snippet: str
    tags: list[str] = []


class FavoriteIn(BaseModel):
    doc_id: int
    chunk_id: int | None = None
    title: str = ""


class FavoriteOut(ORMModel):
    id: int
    user_id: int
    base_id: int | None
    doc_id: int | None
    chunk_id: int | None
    title: str
    created_at: datetime


class ReviewSubmitIn(BaseModel):
    note: str = ""


class ReviewDecisionIn(BaseModel):
    approved: bool
    note: str = ""


class EvalDatasetIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    base_id: int | None = None


class EvalDatasetOut(ORMModel):
    id: int
    name: str
    description: str = ""
    base_id: int | None
    created_at: datetime


class EvalCaseIn(BaseModel):
    question: str = Field(min_length=1)
    expected_answer: str = ""
    expected_doc_ids: list[int] = Field(default_factory=list)


class EvalCaseOut(ORMModel):
    id: int
    dataset_id: int
    question: str
    expected_answer: str = ""
    expected_doc_ids: list[int] = []


class EvalRunOut(ORMModel):
    id: int
    dataset_id: int
    base_id: int | None
    status: str
    total: int
    recall_at_k: float
    mrr: float
    avg_latency_ms: int
    details: list[dict[str, Any]] = []
    created_at: datetime


class ApiKeyIn(BaseModel):
    name: str = Field(min_length=1)
    scopes: list[str] = Field(default_factory=lambda: ["rag:query"])
    expires_days: int | None = None


class ApiKeyOut(ORMModel):
    id: int
    user_id: int
    name: str
    key_prefix: str
    scopes: list[str]
    last_used_at: datetime | None
    expires_at: datetime | None
    revoked: bool
    created_at: datetime


class ApiKeyCreatedOut(ApiKeyOut):
    api_key: str


class ProfileIn(BaseModel):
    display_name: str | None = None
    email: str | None = None


class PasswordIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=10)


class PreferencesIn(BaseModel):
    preferences: dict[str, Any]
