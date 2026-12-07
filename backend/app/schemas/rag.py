from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class QueryIn(BaseModel):
    question: str = Field(min_length=1)
    base_id: int | None = None
    top_k: int = Field(default=5, ge=1, le=20)
    use_rewrite: bool = True
    use_rerank: bool = True
    expand_parent: bool = True


class SearchIn(BaseModel):
    query: str = Field(min_length=1)
    base_id: int | None = None
    top_k: int = Field(default=5, ge=1, le=20)


class SourceOut(BaseModel):
    chunk_id: int
    doc_id: int
    doc_name: str
    seq: int
    score: float
    content: str
    base_id: int
    page_no: int | None = None
    content_type: str = "text"
    bbox: dict[str, Any] | None = None


class StageOut(BaseModel):
    name: str
    label: str
    detail: str = ""
    elapsed_ms: int = 0


class QueryOut(BaseModel):
    answer: str
    sources: list[SourceOut] = []
    rewritten_queries: list[str] = []
    pipeline: list[StageOut] = []
    trace_id: str = ""
    demo: bool = False


class SearchOut(BaseModel):
    results: list[SourceOut] = []
    pipeline: list[StageOut] = []


class PipelineStageOut(BaseModel):
    key: str
    label: str
    description: str
    config: str
    enabled: bool = True


class ConversationIn(BaseModel):
    title: str = "新对话"
    base_id: int | None = None


class ConversationOut(ORMModel):
    id: int
    workspace_id: int | None = None
    user_id: int
    title: str
    base_id: int | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MessageIn(BaseModel):
    question: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


class MessageOut(ORMModel):
    id: int
    conversation_id: int
    role: str
    content: str
    sources: list[SourceOut] = []
    pipeline: list[StageOut] = []
    trace_id: str | None = None
    rating: int | None = None
    created_at: datetime | None = None


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut] = []
