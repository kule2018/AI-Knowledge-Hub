from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User, WikiPage
from app.schemas.wiki import WikiGenerateIn, WikiPageOut, WikiRefreshOut, WikiUpdateIn
from app.services.audit import log
from app.services.notification import notify_base_subscribers
from app.services.tasks import enqueue
from app.services.wiki import WikiService

router = APIRouter(prefix="/wiki", tags=["LLM Wiki"])


@router.get("/pages")
def list_pages(
    status: str | None = None,
    base_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(WikiPage)
    if status:
        query = query.filter(WikiPage.status == status)
    if base_id is not None:
        query = query.filter(WikiPage.base_id == base_id)
    pages = query.order_by(WikiPage.id.desc()).all()
    return {"items": [WikiPageOut.model_validate(page) for page in pages], "total": len(pages)}


@router.post("/generate", response_model=WikiPageOut, status_code=201)
def generate(
    payload: WikiGenerateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        page = WikiService().generate(db, payload.doc_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    log(db, "generate_wiki", user.id, "wiki_page", str(page.id), {"doc_id": payload.doc_id})
    db.commit()
    return page


@router.get("/pages/{page_id}", response_model=WikiPageOut)
def get_page(
    page_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    page = db.query(WikiPage).filter(WikiPage.id == page_id).first()
    if not page:
        raise HTTPException(status_code=404, detail="页面不存在")
    return page


@router.patch("/pages/{page_id}", response_model=WikiPageOut)
def update_page(
    page_id: int,
    payload: WikiUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        page = WikiService().update(db, page_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    if page.status == "published":
        notify_base_subscribers(
            db,
            page.base_id,
            "wiki",
            "Wiki 页面已发布",
            f"{page.title} v{page.version} 已通过审核",
            link="/wiki",
        )
    log(db, "review_wiki", user.id, "wiki_page", str(page_id), {"status": page.status})
    db.commit()
    return page


@router.post("/pages/{page_id}/refresh", response_model=WikiRefreshOut)
def refresh_page(
    page_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        result = WikiService().refresh(db, page_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    log(db, "refresh_wiki", user.id, "wiki_page", str(page_id))
    db.commit()
    return result


@router.post("/pages/{page_id}/async-refresh")
def async_refresh(
    page_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task_id = enqueue("refresh_wiki", page_id)
    return {"task_id": task_id, "status": "queued"}
