from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class TableOut(ORMModel):
    id: int
    doc_id: int
    chunk_id: int | None = None
    base_id: int | None = None
    workspace_id: int | None = None
    name: str
    headers: list[str] = []
    rows: list[list[Any]] = []
    page_no: int | None = None
    sheet_name: str = ""
    confidence: float = 1.0
    created_at: datetime | None = None


class TableAskIn(BaseModel):
    question: str = Field(min_length=1)
    table_ids: list[int] = []


class TableAskOut(BaseModel):
    answer: str
    confidence: float = 0
    table_ids: list[int] = []


class ImageRegionOut(ORMModel):
    id: int
    doc_id: int | None = None
    chunk_id: int | None = None
    workspace_id: int | None = None
    file_key: str
    page_no: int | None = None
    bbox: dict[str, Any] = {}
    text: str = ""
    confidence: float = 0
    width: int | None = None
    height: int | None = None
    source: str
    created_by: int | None = None
    created_at: datetime | None = None


class ImageAskOut(BaseModel):
    answer: str
    confidence: float = 0
    regions: list[dict[str, Any]] = []
    model_used: bool = False
    model: str = "none"
    provider: str = "demo"
