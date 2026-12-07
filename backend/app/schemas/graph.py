from typing import Any

from pydantic import BaseModel

from app.schemas.common import ORMModel


class GraphNodeOut(ORMModel):
    id: int
    name: str
    type: str
    description: str = ""
    doc_ids: list[int] = []
    mentions: int = 0


class GraphEdgeOut(ORMModel):
    id: int
    source_id: int
    target_id: int
    relation: str
    weight: float
    doc_ids: list[int] = []


class GraphOverviewOut(BaseModel):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]
    stats: dict[str, Any] = {}


class GraphQueryOut(BaseModel):
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]
