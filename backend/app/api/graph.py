from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Document, User
from app.schemas.graph import GraphOverviewOut, GraphQueryOut
from app.services.graph import GraphService

router = APIRouter(prefix="/graph", tags=["知识图谱"])


class ExtractIn(BaseModel):
    doc_id: int


@router.get("/overview", response_model=GraphOverviewOut)
def overview(
    limit: int = 200,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return GraphService().overview(db, limit)


@router.get("/entities", response_model=GraphQueryOut)
def entities(
    query: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return GraphService().query(db, query, depth=1) if query else {"nodes": [], "edges": []}


@router.get("/query", response_model=GraphQueryOut)
def query_graph(
    entity: str,
    depth: int = 1,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return GraphService().query(db, entity, depth)


@router.post("/extract")
def extract(
    payload: ExtractIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == payload.doc_id).first()
    if not doc:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="文档不存在")
    text = "\n".join(chunk.content for chunk in doc.chunks)
    result = GraphService().extract_from_document(db, doc.id, text)
    return {"message": "图谱抽取完成", **result}
