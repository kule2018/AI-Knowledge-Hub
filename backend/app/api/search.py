import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Document, Favorite, User
from app.schemas.product import FavoriteIn, FavoriteOut, SearchHit, SearchIn
from app.services.acl import can_access
from app.services.retrieval import RetrievalService

router = APIRouter(prefix="/search", tags=["全局搜索与收藏"])


def _highlight(text: str, query: str) -> str:
    terms = [term for term in re.split(r"\s+", query) if len(term) >= 2]
    result = text
    for term in terms[:5]:
        result = re.sub(f"({re.escape(term)})", r"【\1】", result, flags=re.I, count=2)
    return result[:360]


@router.post("", response_model=list[SearchHit])
def search(
    payload: SearchIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not can_access(db, user, payload.base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")
    found = RetrievalService(db).search(
        payload.query, base_id=payload.base_id, top_k=payload.top_k, use_rerank=True
    )
    doc_ids = {item["doc_id"] for item in found["results"]}
    docs = {
        row.id: row
        for row in db.query(Document).filter(Document.id.in_(doc_ids)).all()
    }
    results: list[SearchHit] = []
    for item in found["results"]:
        doc = docs.get(item["doc_id"])
        if not doc or doc.review_status != "approved":
            continue
        if payload.category_id and doc.category_id != payload.category_id:
            continue
        if payload.tags and not set(payload.tags) & set(doc.tags or []):
            continue
        results.append(
            SearchHit(
                chunk_id=item["chunk_id"],
                doc_id=item["doc_id"],
                doc_name=item["doc_name"],
                base_id=item["base_id"],
                score=item["score"],
                snippet=_highlight(item["content"], payload.query),
                tags=doc.tags or [],
            )
        )
    return results


@router.get("/favorites", response_model=list[FavoriteOut])
def favorites(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(Favorite)
        .filter(Favorite.user_id == user.id)
        .order_by(Favorite.id.desc())
        .all()
    )


@router.post("/favorites", response_model=FavoriteOut, status_code=201)
def add_favorite(
    payload: FavoriteIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == payload.doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    existing = (
        db.query(Favorite)
        .filter(
            Favorite.user_id == user.id,
            Favorite.doc_id == payload.doc_id,
            Favorite.chunk_id == payload.chunk_id,
        )
        .first()
    )
    if existing:
        return existing
    item = Favorite(
        user_id=user.id,
        base_id=doc.base_id,
        doc_id=doc.id,
        chunk_id=payload.chunk_id,
        title=payload.title or doc.name,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/favorites/{favorite_id}")
def remove_favorite(
    favorite_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(Favorite).filter(Favorite.id == favorite_id, Favorite.user_id == user.id).delete()
    db.commit()
    return {"message": "已取消收藏"}
