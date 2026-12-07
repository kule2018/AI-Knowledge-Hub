from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class CreationTemplateIn(BaseModel):
    name: str = Field(min_length=1)
    category: str = "faq"
    prompt: str = ""
    enabled: bool = True


class CreationTemplateOut(ORMModel):
    id: int
    workspace_id: int | None = None
    name: str
    category: str
    prompt: str
    enabled: bool
    created_at: datetime | None = None


class CreationGenerateIn(BaseModel):
    template_id: int
    base_id: int | None = None
    topic: str = ""
    top_k: int = Field(default=5, ge=1, le=20)


class CreationOutputOut(ORMModel):
    id: int
    template_id: int | None = None
    title: str
    content: str
    base_id: int | None = None
    doc_ids: list[int] = []
    created_at: datetime | None = None


class LearningPathIn(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""
    role: str = ""


class LearningStepIn(BaseModel):
    title: str = ""
    doc_id: int | None = None
    chunk_id: int | None = None
    note: str = ""


class LearningPathOut(ORMModel):
    id: int
    workspace_id: int | None = None
    name: str
    description: str
    role: str
    created_at: datetime | None = None


class LearningStepOut(ORMModel):
    id: int
    path_id: int
    title: str
    doc_id: int | None = None
    chunk_id: int | None = None
    seq: int
    note: str
    completed: bool = False


class LearningPathDetailOut(LearningPathOut):
    steps: list[LearningStepOut] = []
    completed: int = 0


class ChatBiIn(BaseModel):
    question: str = Field(min_length=1)


class ChatBiOut(BaseModel):
    answer: str
    data: dict[str, Any] = {}
    chart: list[dict[str, Any]] = []


class BaseTemplateOut(ORMModel):
    id: int
    name: str
    category: str
    description: str
    categories: list[str] = []
    tags: list[str] = []
    config: dict[str, Any] = {}
    is_builtin: bool = True


class BaseTemplateApplyIn(BaseModel):
    template_id: int
    name: str | None = None
