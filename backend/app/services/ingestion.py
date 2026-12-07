import re
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Chunk, Document
from app.services.embeddings import get_embedder
from app.services.lexical import get_lexical
from app.services.storage import get_storage
from app.services.vector import get_vector_store


def _decode(data: bytes) -> str:
    for encoding in ("utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="ignore")


def _block(text: str, page_no: int | None = None, content_type: str = "text", bbox: dict | None = None) -> dict:
    return {"text": text.strip(), "page_no": page_no, "content_type": content_type, "bbox": bbox}


def _looks_like_table(text: str) -> bool:
    lines = [line for line in text.splitlines() if line.strip()]
    if len(lines) < 2:
        return False
    separators = sum(1 for line in lines if "|" in line or "\t" in line)
    return separators >= max(2, len(lines) // 2)


def extract_blocks(data: bytes, filename: str, mime_type: str = "") -> list[dict]:
    suffix = Path(filename).suffix.lower()
    blocks: list[dict] = []
    if settings.DOCLING_ENABLED:
        try:
            from docling.document_converter import DocumentConverter
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=suffix) as tmp:
                tmp.write(data)
                tmp.flush()
                result = DocumentConverter().convert(tmp.name)
                markdown = result.document.export_to_markdown()
                return [_block(part) for part in re.split(r"\n\s*\n", markdown) if part.strip()]
        except Exception:
            pass
    if suffix in {".md", ".txt", ".csv", ".json", ".log", ".yaml", ".yml", ".html"}:
        for part in re.split(r"\n\s*\n", _decode(data)):
            if part.strip():
                blocks.append(_block(part, content_type="table" if suffix == ".csv" and _looks_like_table(part) else "text"))
        return blocks
    if suffix == ".pdf":
        try:
            from io import BytesIO

            from pypdf import PdfReader

            for page_no, page in enumerate(PdfReader(BytesIO(data)).pages, start=1):
                for part in re.split(r"\n\s*\n", page.extract_text() or ""):
                    if part.strip():
                        blocks.append(_block(part, page_no=page_no, content_type="table" if _looks_like_table(part) else "text"))
        except ImportError:
            return []
        return blocks
    if suffix in {".docx", ".doc"}:
        try:
            from io import BytesIO

            from docx import Document as DocxDocument

            doc = DocxDocument(BytesIO(data))
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    blocks.append(_block(paragraph.text))
            for table_no, table in enumerate(doc.tables, start=1):
                lines = [
                    "| " + " | ".join(cell.text.strip() for cell in row.cells) + " |"
                    for row in table.rows
                ]
                blocks.append(_block("\n".join(lines), content_type="table", bbox={"table": table_no}))
        except ImportError:
            return []
        return blocks
    if suffix in {".pptx", ".ppt"}:
        try:
            from io import BytesIO

            from pptx import Presentation

            prs = Presentation(BytesIO(data))
            for slide_no, slide in enumerate(prs.slides, start=1):
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        blocks.append(_block(shape.text, page_no=slide_no))
                    if getattr(shape, "has_table", False):
                        lines = [
                            "| " + " | ".join(cell.text.strip() for cell in row.cells) + " |"
                            for row in shape.table.rows
                        ]
                        blocks.append(_block("\n".join(lines), page_no=slide_no, content_type="table"))
        except ImportError:
            return []
        return blocks
    if suffix in {".xlsx", ".xls"}:
        try:
            from io import BytesIO

            from openpyxl import load_workbook

            workbook = load_workbook(BytesIO(data), read_only=True, data_only=True)
            for sheet_no, sheet in enumerate(workbook.worksheets, start=1):
                rows = [row for row in sheet.iter_rows(values_only=True) if any(cell is not None for cell in row)]
                if not rows:
                    continue
                width = len(rows[0])
                lines = ["| " + " | ".join(str(c) if c is not None else "" for c in rows[0]) + " |"]
                lines.append("| " + " | ".join(["---"] * width) + " |")
                for row in rows[1:]:
                    lines.append("| " + " | ".join(str(c) if c is not None else "" for c in row) + " |")
                blocks.append(_block("\n".join(lines), page_no=sheet_no, content_type="table", bbox={"sheet": sheet.title}))
        except ImportError:
            return []
        return blocks
    if suffix in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}:
        if settings.PADDLEOCR_ENABLED:
            try:
                from paddleocr import PaddleOCR

                result = PaddleOCR(use_angle_cls=True, lang="ch").ocr(data)
                for page in result or []:
                    for line in page:
                        points = [[float(x), float(y)] for x, y in (line[0] or [])]
                        blocks.append(_block(line[1][0], content_type="image", bbox={"points": points}))
            except Exception:
                return []
        return blocks
    for part in re.split(r"\n\s*\n", _decode(data)):
        if part.strip():
            blocks.append(_block(part))
    return blocks


def extract_text(data: bytes, filename: str, mime_type: str = "") -> str:
    return "\n\n".join(block["text"] for block in extract_blocks(data, filename, mime_type))


def _meta_at(spans: list[tuple[int, int, dict]], offset: int) -> dict:
    for start, end, meta in spans:
        if start <= offset < end:
            return {"page_no": meta.get("page_no"), "content_type": meta.get("content_type", "text"), "bbox": meta.get("bbox")}
    last = spans[-1][2] if spans else {}
    return {"page_no": last.get("page_no"), "content_type": last.get("content_type", "text"), "bbox": last.get("bbox")}


def split_chunks(blocks: list[dict]) -> list[tuple[dict, list[dict]]]:
    groups: list[list[dict]] = []
    buffer: list[dict] = []
    length = 0
    for block in blocks:
        if not block.get("text"):
            continue
        if buffer and length + len(block["text"]) + 2 > settings.CHUNK_SIZE:
            groups.append(buffer)
            buffer = []
            length = 0
        buffer.append(block)
        length += len(block["text"]) + (2 if len(buffer) > 1 else 0)
    if buffer:
        groups.append(buffer)

    result: list[tuple[dict, list[dict]]] = []
    for parts in groups:
        parent_text = "\n\n".join(part["text"] for part in parts)
        spans: list[tuple[int, int, dict]] = []
        pos = 0
        for part in parts:
            spans.append((pos, pos + len(part["text"]), part))
            pos += len(part["text"]) + 2
        parent_meta = _meta_at(spans, 0)
        parent = {"text": parent_text, **parent_meta}
        children: list[dict] = []
        start = 0
        while start < len(parent_text):
            end = min(start + settings.CHILD_CHUNK_SIZE, len(parent_text))
            children.append({"text": parent_text[start:end], **_meta_at(spans, start)})
            if end >= len(parent_text):
                break
            start = end - settings.CHILD_OVERLAP
        result.append((parent, children))
    return result


def delete_document_index(db: Session, doc_id: int) -> list[int]:
    chunk_ids = [row.id for row in db.query(Chunk.id).filter(Chunk.doc_id == doc_id).all()]
    if chunk_ids:
        get_lexical().delete(chunk_ids)
        get_vector_store().delete(chunk_ids)
        db.query(Chunk).filter(Chunk.id.in_(chunk_ids)).delete(synchronize_session=False)
        db.flush()
    return chunk_ids


def process_document(db: Session, doc_id: int) -> dict[str, Any]:
    doc = db.query(Document).filter(Document.id == doc_id).first()
    if not doc:
        return {"ok": False, "error": "文档不存在"}
    doc.status = "processing"
    db.commit()
    try:
        data = get_storage().load(doc.file_key)
        blocks = extract_blocks(data, doc.name, doc.mime_type)
        text = "\n\n".join(block["text"] for block in blocks)
        if not text.strip():
            raise ValueError("未提取到可索引的文本，请启用 Docling/PaddleOCR 或更换文件格式")
        delete_document_index(db, doc.id)

        embedder = get_embedder()
        lexical = get_lexical(db)
        vector_store = get_vector_store(db)
        child_texts: list[str] = []
        parent_records: list[tuple[Chunk, list[dict]]] = []
        for index, (parent_info, children) in enumerate(split_chunks(blocks)):
            parent = Chunk(
                doc_id=doc.id,
                base_id=doc.base_id,
                seq=index,
                level="parent",
                content=parent_info["text"],
                tokens=len(parent_info["text"]),
                page_no=parent_info.get("page_no"),
                content_type=parent_info.get("content_type", "text"),
                bbox=parent_info.get("bbox"),
                meta={"version": doc.version},
            )
            db.add(parent)
            db.flush()
            parent_records.append((parent, children))
            child_texts.extend(child["text"] for child in children)

        embeddings = embedder.embed(child_texts) if child_texts else []
        seq = 0
        child_index = 0
        for parent, children in parent_records:
            for child_info in children:
                child_text = child_info["text"]
                vector = embeddings[child_index] if child_index < len(embeddings) else []
                child_index += 1
                child = Chunk(
                    doc_id=doc.id,
                    base_id=doc.base_id,
                    parent_id=parent.id,
                    seq=seq,
                    level="child",
                    content=child_text,
                    tokens=len(child_text),
                    page_no=child_info.get("page_no"),
                    content_type=child_info.get("content_type", "text"),
                    bbox=child_info.get("bbox"),
                    embedding=vector,
                    meta={"version": doc.version},
                )
                seq += 1
                db.add(child)
                db.flush()
                lexical.add(child.id, child_text)
                vector_store.add(child.id, vector, doc.base_id)

        doc.status = "indexed"
        doc.error = ""
        db.commit()

        try:
            from app.services.multimodal import extract_document_tables

            extract_document_tables(db, doc.id)
        except Exception:
            pass

        from app.services.notification import notify_base_subscribers

        notify_base_subscribers(
            db,
            doc.base_id,
            "document",
            "知识库文档已更新",
            f"{doc.name} v{doc.version} 已完成解析与索引",
            link="/knowledge",
        )
        db.commit()

        from app.services.graph import GraphService

        GraphService().extract_from_document(db, doc.id, text)
        if settings.AUTO_WIKI:
            from app.services.wiki import WikiService

            WikiService().generate(db, doc.id)
        return {"ok": True, "chunks": child_index}
    except Exception as exc:
        db.rollback()
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if doc:
            doc.status = "failed"
            doc.error = str(exc)[:500]
            db.commit()
        return {"ok": False, "error": str(exc)}


def create_document(db: Session, base_id: int, filename: str, data: bytes) -> Document:
    from app.services.storage import make_object_key

    key = make_object_key(base_id, filename)
    get_storage().save(key, data)
    doc = Document(
        base_id=base_id,
        name=filename,
        file_key=key,
        file_size=len(data),
        mime_type="application/octet-stream",
        status="pending",
        version=1,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc
