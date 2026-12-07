from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Category, Document, Tag, User
from app.schemas.product import CategoryIn, CategoryOut, DocumentMetaIn, TagIn, TagOut
from app.services.audit import log

router = APIRouter(prefix="/taxonomy", tags=["分类与标签"])


@router.get("/categories", response_model=list[CategoryOut])
def categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Category).order_by(Category.id).all()


@router.post("/categories", response_model=CategoryOut, status_code=201)
def create_category(
    payload: CategoryIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if db.query(Category).filter(Category.name == payload.name).first():
        raise HTTPException(status_code=400, detail="分类已存在")
    category = Category(**payload.model_dump())
    db.add(category)
    db.flush()
    log(db, "create_category", user.id, "category", str(category.id))
    db.commit()
    db.refresh(category)
    return category


@router.delete("/categories/{category_id}")
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(Category).filter(Category.id == category_id).delete()
    db.commit()
    return {"message": "分类已删除"}


@router.get("/tags", response_model=list[TagOut])
def tags(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(Tag).order_by(Tag.id).all()


@router.post("/tags", response_model=TagOut, status_code=201)
def create_tag(
    payload: TagIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if db.query(Tag).filter(Tag.name == payload.name).first():
        raise HTTPException(status_code=400, detail="标签已存在")
    tag = Tag(**payload.model_dump())
    db.add(tag)
    db.flush()
    log(db, "create_tag", user.id, "tag", str(tag.id))
    db.commit()
    db.refresh(tag)
    return tag


@router.delete("/tags/{tag_id}")
def delete_tag(
    tag_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(Tag).filter(Tag.id == tag_id).delete()
    db.commit()
    return {"message": "标签已删除"}


@router.patch("/documents/{doc_id}/meta")
def update_document_meta(
    doc_id: int,
    payload: DocumentMetaIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    if payload.tags is not None:
        doc.tags = payload.tags
    if payload.category_id is not None:
        doc.category_id = payload.category_id
    log(db, "update_doc_meta", user.id, "document", str(doc_id))
    db.commit()
    return {"id": doc_id, "tags": doc.tags, "category_id": doc.category_id}
