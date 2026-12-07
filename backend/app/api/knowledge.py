from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.config import BASE_DIR, settings
from app.db.models import AuditLog, Chunk, Document, DocumentVersion, KnowledgeBase, Workspace
from app.schemas.business import DocumentVersionOut
from app.schemas.knowledge import (
    AuditLogOut,
    DocumentDetailOut,
    DocumentOut,
    KnowledgeBaseCreate,
    KnowledgeBaseOut,
    KnowledgeStatsOut,
)
from app.services.acl import can_access, visible_base_ids
from app.services.audit import log
from app.services.content_safety import scan_text
from app.services.ingestion import create_document, delete_document_index
from app.services.storage import get_storage, make_object_key
from app.services.tasks import enqueue
from app.db.models import User

router = APIRouter(prefix="/knowledge", tags=["知识管理"])


@router.get("/bases", response_model=list[KnowledgeBaseOut])
def list_bases(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    visible = visible_base_ids(db, user)
    return (
        db.query(KnowledgeBase)
        .filter(KnowledgeBase.id.in_(visible))
        .order_by(KnowledgeBase.id)
        .all()
    )


@router.post("/bases", response_model=KnowledgeBaseOut, status_code=201)
def create_base(
    payload: KnowledgeBaseCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    base = KnowledgeBase(
        workspace_id=user.current_workspace_id or 1,
        name=payload.name,
        description=payload.description,
        acl=payload.acl,
        owner_id=user.id,
    )
    db.add(base)
    db.flush()
    log(db, "create_base", user.id, "knowledge_base", str(base.id), {"name": base.name})
    db.commit()
    db.refresh(base)
    return base


@router.delete("/bases/{base_id}")
def delete_base(
    base_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    base = db.query(KnowledgeBase).filter(KnowledgeBase.id == base_id).first()
    if not base:
        return {"message": "知识库不存在"}
    for doc in db.query(Document).filter(Document.base_id == base_id).all():
        delete_document_index(db, doc.id)
        get_storage().delete(doc.file_key)
    db.delete(base)
    log(db, "delete_base", user.id, "knowledge_base", str(base_id))
    db.commit()
    return {"message": "知识库已删除"}


@router.get("/documents")
def list_documents(
    base_id: int | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    visible = visible_base_ids(db, user)
    query = db.query(Document).filter(Document.base_id.in_(visible))
    if base_id is not None:
        if base_id not in visible:
            raise HTTPException(status_code=403, detail="无权访问该知识库")
        query = query.filter(Document.base_id == base_id)
    total = query.count()
    items = (
        query.order_by(Document.id.desc())
        .offset((page - 1) * size)
        .limit(size)
        .all()
    )
    return {"items": [DocumentOut.model_validate(item) for item in items], "total": total}


@router.post("/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    base_id: int = Form(...),
    tags: str = Form(""),
    category_id: int | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not can_access(db, user, base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")
    base = db.query(KnowledgeBase).filter(KnowledgeBase.id == base_id).first()
    if not base:
        raise HTTPException(status_code=404, detail="知识库不存在")
    data = await file.read()
    filename = file.filename or "untitled.txt"
    existing = (
        db.query(Document)
        .filter(Document.base_id == base_id, Document.name == filename)
        .first()
    )
    if existing:
        db.add(
            DocumentVersion(
                doc_id=existing.id,
                version=existing.version,
                file_key=existing.file_key,
                file_size=existing.file_size,
                name=existing.name,
                note="上传新版本前自动归档",
            )
        )
        new_key = make_object_key(base_id, filename)
        get_storage().save(new_key, data)
        existing.file_key = new_key
        existing.file_size = len(data)
        existing.version += 1
        existing.status = "pending"
        existing.error = ""
        doc = existing
    else:
        doc = create_document(db, base_id, filename, data)
    doc.workspace_id = base.workspace_id or user.current_workspace_id or 1
    doc.owner_id = user.id
    scan = scan_text(db, data.decode("utf-8", errors="ignore"), doc.workspace_id, doc.id)
    if scan.status == "blocked":
        doc.status = "failed"
        doc.error = "内容安全扫描未通过：检测到违规内容"
        db.commit()
        raise HTTPException(status_code=422, detail=doc.error)
    parsed_tags = [tag.strip() for tag in tags.split(",") if tag.strip()]
    if parsed_tags:
        doc.tags = parsed_tags
    if category_id is not None:
        doc.category_id = category_id
    pending_review = settings.REQUIRE_DOC_REVIEW
    doc.review_status = "pending" if pending_review else "approved"
    doc.status = "pending_review" if pending_review else "pending"
    doc.submitted_at = datetime.utcnow() if pending_review else None
    task_id = None if pending_review else enqueue("process_document", doc.id)
    log(
        db, "upload_document", user.id, "document", str(doc.id),
        {"name": doc.name, "base_id": base_id, "version": doc.version, "task_id": task_id},
    )
    db.commit()
    db.refresh(doc)
    return doc


@router.get("/documents/{doc_id}", response_model=DocumentDetailOut)
def get_document(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    return doc


@router.delete("/documents/{doc_id}")
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        return {"message": "文档不存在"}
    delete_document_index(db, doc_id)
    get_storage().delete(doc.file_key)
    db.delete(doc)
    log(db, "delete_document", user.id, "document", str(doc_id))
    db.commit()
    return {"message": "文档已删除"}


@router.post("/documents/{doc_id}/reindex")
def reindex_document(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="文档不存在")
    task_id = enqueue("process_document", doc_id)
    log(db, "reindex", user.id, "document", str(doc_id), {"task_id": task_id})
    db.commit()
    return {"task_id": task_id, "status": "queued"}


@router.get("/documents/{doc_id}/versions", response_model=list[DocumentVersionOut])
def document_versions(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        db.query(DocumentVersion)
        .filter(DocumentVersion.doc_id == doc_id)
        .order_by(DocumentVersion.version.desc())
        .all()
    )


@router.post("/documents/{doc_id}/versions/{version_id}/restore")
def restore_version(
    doc_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    version = (
        db.query(DocumentVersion)
        .filter(DocumentVersion.id == version_id, DocumentVersion.doc_id == doc_id)
        .first()
    )
    if not doc or not version:
        raise HTTPException(status_code=404, detail="文档或版本不存在")
    db.add(
        DocumentVersion(
            doc_id=doc.id,
            version=doc.version,
            file_key=doc.file_key,
            file_size=doc.file_size,
            name=doc.name,
            note="回滚前自动归档",
        )
    )
    doc.file_key = version.file_key
    doc.file_size = version.file_size
    doc.name = version.name
    doc.version += 1
    doc.status = "pending"
    db.flush()
    task_id = enqueue("process_document", doc.id)
    log(db, "restore_version", user.id, "document", str(doc_id), {"version": version.version, "task_id": task_id})
    db.commit()
    return {"task_id": task_id, "version": doc.version}


@router.get("/stats", response_model=KnowledgeStatsOut)
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.db.models import Chunk

    visible = visible_base_ids(db, user)
    return {
        "base_count": len(visible),
        "visible_docs": db.query(Document).filter(Document.base_id.in_(visible)).count(),
        "indexed_docs": db.query(Document)
        .filter(Document.base_id.in_(visible), Document.status == "indexed")
        .count(),
        "chunk_count": db.query(Chunk)
        .filter(Chunk.base_id.in_(visible), Chunk.level == "child")
        .count(),
    }


@router.get("/audit-logs", response_model=list[AuditLogOut])
def audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()


@router.get("/documents/{doc_id}/preview")
def document_preview(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc or not can_access(db, user, doc.base_id):
        raise HTTPException(status_code=404, detail="文档不存在或无权访问")
    doc.last_accessed_at = datetime.utcnow()
    db.commit()
    chunks = (
        db.query(Chunk)
        .filter(Chunk.doc_id == doc_id)
        .order_by(Chunk.page_no.asc().nullslast(), Chunk.seq.asc())
        .all()
    )
    return {
        "doc": {
            "id": doc.id, "name": doc.name, "version": doc.version,
            "mime_type": doc.mime_type, "file_size": doc.file_size,
        },
        "chunks": [
            {
                "id": c.id, "seq": c.seq, "level": c.level,
                "content": c.content, "page_no": c.page_no,
                "content_type": c.content_type or "text", "bbox": c.bbox,
            }
            for c in chunks
        ],
        "page_count": max([c.page_no or 0 for c in chunks] or [0]),
    }


@router.get("/documents/{doc_id}/file")
def document_file(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc or not can_access(db, user, doc.base_id):
        raise HTTPException(status_code=404, detail="文档不存在或无权访问")
    workspace_id = doc.workspace_id or user.current_workspace_id or 1
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    if workspace and workspace.download_disabled:
        raise HTTPException(status_code=403, detail="当前工作空间已禁用文档下载")
    try:
        data = bytes(get_storage().load(doc.file_key))
    except Exception:
        raise HTTPException(status_code=404, detail="文件不存在")
    watermark = ""
    if workspace and workspace.watermark_enabled:
        watermark = f"{user.email} · {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} · Knowledge Hub"
        if doc.name.lower().endswith((".md", ".txt", ".csv", ".json", ".log", ".yaml", ".yml")):
            data += f"\n\n---\n水印：{watermark}\n".encode("utf-8")
    doc.last_accessed_at = datetime.utcnow()
    db.commit()
    log(db, "download_document", user.id, "document", str(doc_id), {"watermark": watermark})
    filename = doc.name.replace('"', "")
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    if watermark:
        headers["X-Document-Watermark"] = watermark.encode("utf-8").hex()
    return Response(content=data, media_type="application/octet-stream", headers=headers)
