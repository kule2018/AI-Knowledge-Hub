import re
from io import BytesIO

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import token_hash
from app.db.models import Chunk, Document, ImageAsset, TableData
from app.services.llm import get_llm
from app.services.storage import get_storage, make_object_key


def parse_markdown_table(text: str) -> tuple[list[str], list[list[str]]]:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    rows: list[list[str]] = []
    for line in lines:
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", cell or "") for cell in cells):
            continue
        rows.append(cells)
    if not rows:
        return [], []
    headers = rows[0]
    return headers, rows[1:]


def tables_to_markdown(tables: list[TableData], max_rows: int = 30) -> str:
    parts = []
    for table in tables:
        headers = table.headers or []
        rows = (table.rows or [])[:max_rows]
        lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
        for row in rows:
            cells = [str(cell) if cell is not None else "" for cell in row]
            cells += [""] * (len(headers) - len(cells))
            lines.append("| " + " | ".join(cells[: len(headers)]) + " |")
        parts.append(f"【表格 {table.id}：{table.name}】\n" + "\n".join(lines))
    return "\n\n".join(parts)


def extract_document_tables(db: Session, doc_id: int) -> list[TableData]:
    chunks = (
        db.query(Chunk)
        .filter(Chunk.doc_id == doc_id, Chunk.content_type == "table")
        .all()
    )
    doc = db.query(Document).filter(Document.id == doc_id).first()
    existing = {r.chunk_id for r in db.query(TableData).filter(TableData.doc_id == doc_id).all()}
    created = []
    for chunk in chunks:
        if chunk.id in existing:
            continue
        headers, rows = parse_markdown_table(chunk.content)
        if not headers:
            continue
        name = (chunk.bbox or {}).get("sheet") or f"表格 {len(created) + 1}"
        row = TableData(
            doc_id=doc_id, chunk_id=chunk.id,
            base_id=chunk.base_id,
            workspace_id=doc.workspace_id if doc else None,
            name=name, headers=headers, rows=rows,
            page_no=chunk.page_no,
            sheet_name=(chunk.bbox or {}).get("sheet", ""),
        )
        db.add(row)
        created.append(row)
    db.commit()
    return created


def answer_table_question(question: str, tables: list[TableData]) -> dict:
    context = tables_to_markdown(tables)
    if not context:
        return {"answer": "未找到可用表格数据", "confidence": 0, "table_ids": []}
    messages = [
        {
            "role": "system",
            "content": (
                "你是表格分析助手。严格依据表格数据回答问题，需要计算时给出计算过程。"
                "如果表格数据不足请明确说明。使用简体中文 Markdown 回答，必要时用表格展示结果。"
                "\n\n" + context
            ),
        },
        {"role": "user", "content": question},
    ]
    answer = get_llm().chat(messages)
    return {
        "answer": answer,
        "confidence": 0.9 if tables else 0,
        "table_ids": [t.id for t in tables],
    }


def ocr_image(data: bytes, filename: str = "upload.png") -> list[dict]:
    if not settings.PADDLEOCR_ENABLED:
        return []
    try:
        from paddleocr import PaddleOCR

        result = PaddleOCR(use_angle_cls=True, lang="ch").ocr(data)
        regions = []
        for page in result or []:
            for line in page:
                points = [[float(x), float(y)] for x, y in (line[0] or [])]
                text, confidence = line[1] if len(line) > 1 else ("", 0)
                regions.append({
                    "text": str(text),
                    "confidence": float(confidence),
                    "bbox": points,
                })
        return regions
    except Exception:
        return []


def save_uploaded_image(db: Session, data: bytes, filename: str, workspace_id: int, user_id: int) -> ImageAsset:
    key = make_object_key(0, filename) + ".image"
    get_storage().save(key, data)
    regions = ocr_image(data, filename)
    text = "\n".join(r["text"] for r in regions)
    confidence = sum(r["confidence"] for r in regions) / len(regions) if regions else 0
    row = ImageAsset(
        workspace_id=workspace_id,
        file_key=key,
        text=text,
        confidence=confidence,
        bbox={"regions": regions},
        source="upload",
        created_by=user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def answer_image_question(
    question: str,
    regions: list[dict],
    image_bytes: bytes | None = None,
    mime: str = "image/jpeg",
) -> dict:
    from app.services.vision import get_vision

    vision = get_vision()
    if image_bytes and vision.__class__.__name__ != "DemoVision":
        result = vision.chat(
            question,
            [(image_bytes, mime)],
            system="你是企业知识助手。请仔细观察图片并准确回答问题，使用简体中文，不要编造图片中不存在的内容。",
            regions=regions,
        )
        return {
            "answer": result.answer,
            "confidence": 0.95 if result.model_used else 0,
            "regions": result.regions[:8],
            "model_used": result.model_used,
            "model": result.model,
            "provider": result.provider,
        }

    text = "\n".join(
        f"- {r['text']}（置信度 {r['confidence']:.2f}）"
        for r in regions if r.get("text")
    )
    if not text:
        return {
            "answer": "图片未识别到文字。可配置视觉模型 VISION_API_KEY 启用真正的图像理解，或启用 PADDLEOCR 获取 OCR 辅助信息。",
            "confidence": 0,
            "regions": [],
            "model_used": False,
            "model": "none",
            "provider": "demo",
        }
    messages = [
        {
            "role": "system",
            "content": (
                "你是图片理解助手。基于 OCR 识别出的文字回答用户问题，"
                "引用时保留置信度信息，不要编造图片中不存在的内容。"
                "\n\nOCR 文本：\n" + text
            ),
        },
        {"role": "user", "content": question},
    ]
    answer = get_llm().chat(messages)
    matched = [r for r in regions if question[:4] in r.get("text", "")][:8] or regions[:8]
    return {
        "answer": answer, "confidence": 0.75, "regions": matched,
        "model_used": False, "model": "ocr+llm", "provider": "ocr",
    }
