from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.schemas.common import ORMModel


class WikiGenerateIn(BaseModel):
    doc_id: int


class WikiPageOut(ORMModel):
    id: int
    base_id: int
    doc_id: int | None
    title: str
    summary: str = ""
    content: str = ""
    status: str
    version: int
    source_version: int
    linked_page_ids: list[int] = []
    review_note: str = ""
    created_at: datetime
    updated_at: datetime


class WikiUpdateIn(BaseModel):
    title: str | None = None
    content: str | None = None
    summary: str | None = None
    status: str | None = None
    review_note: str | None = None


class WikiRefreshOut(BaseModel):
    page_id: int
    updated: bool
    version: int
    detail: str = ""
