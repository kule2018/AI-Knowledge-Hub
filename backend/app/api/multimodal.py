from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import ImageAsset, MultimodalQuery, TableData, User
from app.schemas.multimodal import (
    ImageAskOut, ImageRegionOut, TableAskIn, TableAskOut, TableOut,
)
from app.services.acl import can_access
from app.services.audit import log
from app.services.enterprise import ws_id
from app.services.multimodal import (
    answer_image_question, answer_table_question, extract_document_tables, save_uploaded_image,
)
from app.services.storage import get_storage

router = APIRouter(prefix="/multimodal", tags=["多模态深度问答"])


@router.post("/documents/{doc_id}/extract-tables")
def extract_tables(
    doc_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = extract_document_tables(db, doc_id)
    return {"message": "表格抽取完成", "created": len(rows)}


@router.get("/tables", response_model=list[TableOut])
def tables(
    doc_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(TableData)
    if doc_id:
        query = query.filter(TableData.doc_id == doc_id)
    return query.order_by(TableData.id.desc()).limit(100).all()


@router.get("/tables/{table_id}")
def get_table(
    table_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(TableData).filter(TableData.id == table_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="表格不存在")
    return {
        "id": row.id, "name": row.name, "headers": row.headers or [],
        "rows": row.rows or [], "page_no": row.page_no,
        "sheet_name": row.sheet_name, "confidence": row.confidence,
        "doc_id": row.doc_id,
    }


@router.post("/tables/ask", response_model=TableAskOut)
def ask_table(
    payload: TableAskIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ids = payload.table_ids or []
    if not ids:
        raise HTTPException(status_code=400, detail="请选择要查询的表格")
    rows = db.query(TableData).filter(TableData.id.in_(ids)).all()
    if not rows:
        raise HTTPException(status_code=404, detail="表格不存在")
    for table in rows:
        base = db.query(TableData).filter(TableData.id == table.id).first()
        if base and base.base_id and not can_access(db, user, base.base_id):
            raise HTTPException(status_code=403, detail="无权访问该表格")
    result = answer_table_question(payload.question, rows)
    db.add(
        MultimodalQuery(
            workspace_id=ws_id(user), user_id=user.id,
            question=payload.question, answer=result["answer"],
            table_ids=ids, confidence=result["confidence"],
        )
    )
    db.commit()
    return result


@router.get("/tables/{table_id}/export")
def export_table(
    table_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(TableData).filter(TableData.id == table_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="表格不存在")
    lines = [",".join(str(h) for h in (row.headers or []))]
    for record in row.rows or []:
        lines.append(",".join(str(c) if c is not None else "" for c in record))
    data = "\ufeff" + "\n".join(lines)
    return Response(
        content=data.encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="table_{table_id}.csv"'},
    )


@router.post("/images/upload", status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="图片不能超过 20MB")
    row = save_uploaded_image(db, data, file.filename or "image.png", ws_id(user), user.id)
    return {
        "id": row.id, "file_key": row.file_key,
        "text": row.text, "confidence": row.confidence,
        "regions": row.bbox.get("regions", []),
    }


@router.get("/images/{image_id}", response_model=ImageRegionOut)
def get_image(
    image_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(ImageAsset).filter(ImageAsset.id == image_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="图片不存在")
    return ImageRegionOut.model_validate(row)


@router.get("/images/{image_id}/file")
def image_file(
    image_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(ImageAsset).filter(ImageAsset.id == image_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="图片不存在")
    try:
        data = get_storage().load(row.file_key)
    except Exception:
        raise HTTPException(status_code=404, detail="图片文件丢失")
    return Response(content=data, media_type="image/png")


@router.post("/images/ask", response_model=ImageAskOut)
def ask_image(
    image_id: int,
    question: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(ImageAsset).filter(ImageAsset.id == image_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="图片不存在")
    regions = (row.bbox or {}).get("regions", [])
    try:
        image_bytes = get_storage().load(row.file_key)
    except Exception:
        image_bytes = None
    result = answer_image_question(question, regions, image_bytes, "image/png")
    db.add(
        MultimodalQuery(
            workspace_id=ws_id(user), user_id=user.id,
            question=question, answer=result["answer"],
            image_keys=[row.file_key], regions=result["regions"],
            confidence=result["confidence"],
        )
    )
    db.commit()
    return result


@router.post("/hybrid/ask")
async def hybrid_ask(
    question: str = Form(...),
    image_id: int | None = Form(None),
    table_ids: str = Form(""),
    base_id: int | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.retrieval import RetrievalService

    if base_id and not can_access(db, user, base_id):
        raise HTTPException(status_code=403, detail="无权访问该知识库")

    parts: list[str] = []
    regions: list[dict] = []
    image_keys: list[str] = []

    image_bytes: bytes | None = None
    if image_id:
        image = db.query(ImageAsset).filter(ImageAsset.id == image_id).first()
        if image:
            regions = (image.bbox or {}).get("regions", [])
            image_keys = [image.file_key]
            try:
                image_bytes = get_storage().load(image.file_key)
            except Exception:
                image_bytes = None
            if regions:
                parts.append("OCR 文字：\n" + "\n".join(r["text"] for r in regions if r.get("text")))

    ids = [int(x) for x in table_ids.split(",") if x.strip().isdigit()]
    tables = db.query(TableData).filter(TableData.id.in_(ids)).all() if ids else []
    if tables:
        from app.services.multimodal import tables_to_markdown
        parts.append(tables_to_markdown(tables))

    rag = RetrievalService(db).query(question, base_id=base_id, top_k=5)
    parts.append("知识库资料：\n" + "\n".join(
        f"- {s['doc_name']}: {s['content'][:500]}" for s in rag["sources"]
    ))

    from app.services.vision import get_vision

    vision = get_vision()
    images = [(image_bytes, "image/png")] if image_bytes else []
    if images and vision.__class__.__name__ != "DemoVision":
        vr = vision.chat(
            question,
            images,
            system=(
                "你是多模态知识助手。综合表格数据、知识库资料与图片内容回答问题。"
                "严格依据提供内容，不要编造；使用简体中文 Markdown，必要时用表格呈现。"
                "\n\n" + "\n\n".join(parts)
            ),
            regions=regions,
        )
        answer = vr.answer
    else:
        from app.services.llm import get_llm

        answer = get_llm().chat([
            {
                "role": "system",
                "content": (
                    "你是多模态知识助手。综合表格数据、图片文字与知识库资料回答问题。"
                    "严格依据提供内容，不要编造；使用简体中文 Markdown，必要时用表格呈现。"
                    "\n\n" + "\n\n".join(parts)
                ),
            },
            {"role": "user", "content": question},
        ])
    db.add(
        MultimodalQuery(
            workspace_id=ws_id(user), user_id=user.id,
            question=question, answer=answer,
            image_keys=image_keys, regions=regions[:8],
            table_ids=[t.id for t in tables],
            confidence=0.85,
        )
    )
    db.commit()
    return {
        "answer": answer,
        "sources": rag["sources"],
        "tables": [{"id": t.id, "name": t.name} for t in tables],
        "regions": regions[:8],
        "image_id": image_id,
    }


@router.get("/vision/status")
def vision_status(user: User = Depends(get_current_user)):
    from app.services.vision import vision_status as _status

    return _status()


@router.post("/vision/test")
def vision_test(
    question: str = "请描述这张图片的内容",
    image_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.vision import get_vision

    images: list[tuple[bytes, str]] = []
    regions: list[dict] = []
    if image_id:
        row = db.query(ImageAsset).filter(ImageAsset.id == image_id).first()
        if row:
            regions = (row.bbox or {}).get("regions", [])
            try:
                images.append((get_storage().load(row.file_key), "image/png"))
            except Exception:
                pass
    result = get_vision().chat(question, images, regions=regions)
    return {
        "answer": result.answer,
        "provider": result.provider,
        "model": result.model,
        "model_used": result.model_used,
    }


@router.get("/queries")
def queries(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(MultimodalQuery)
        .filter(MultimodalQuery.user_id == user.id)
        .order_by(MultimodalQuery.id.desc())
        .limit(50)
        .all()
    )
