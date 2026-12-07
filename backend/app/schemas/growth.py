from typing import Any

from pydantic import BaseModel, Field


class TicketToKnowledgeIn(BaseModel):
    base_id: int
    answer: str = ""
    require_review: bool = False


class PortalIn(BaseModel):
    slug: str = Field(min_length=1)
    name: str = Field(min_length=1)
    base_ids: list[int] = []
    domain: str = ""
    branding: dict[str, Any] = {}
    enabled: bool = True
