from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class KnowledgeBaseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    acl: list[str] = Field(default_factory=list)


class KnowledgeBaseOut(ORMModel):
    id: int
    name: str
    description: str = ""
    acl: list[str] = []
    owner_id: int | None = None
    created_at: datetime


class ChunkOut(ORMModel):
    id: int
    doc_id: int
    parent_id: int | None = None
    seq: int
    level: str
    content: str
    tokens: int
    meta: dict[str, Any] = {}


class DocumentOut(ORMModel):
    id: int
    base_id: int
    name: str
    file_size: int
    mime_type: str
    status: str
    review_status: str = "approved"
    review_note: str = ""
    tags: list[str] = []
    category_id: int | None = None
    version: int
    error: str = ""
    created_at: datetime
    updated_at: datetime


class DocumentDetailOut(DocumentOut):
    chunks: list[ChunkOut] = []


class KnowledgeStatsOut(BaseModel):
    base_count: int
    visible_docs: int
    indexed_docs: int
    chunk_count: int


class AuditLogOut(ORMModel):
    id: int
    user_id: int | None = None
    action: str
    target_type: str
    target_id: str
    detail: dict[str, Any] = {}
    created_at: datetime
