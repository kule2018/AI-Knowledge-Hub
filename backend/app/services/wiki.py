import re
from pathlib import Path

from sqlalchemy.orm import Session

from app.db.models import Chunk, Document, GraphNode, WikiPage
from app.schemas.wiki import WikiUpdateIn


class WikiService:
    def _entities_for_doc(self, db: Session, doc_id: int) -> list[GraphNode]:
        return [
            node
            for node in db.query(GraphNode).all()
            if doc_id in (node.doc_ids or [])
        ]

    def _related_pages(self, db: Session, page: WikiPage, entities: list[GraphNode]) -> list[int]:
        doc_ids = {doc_id for node in entities for doc_id in (node.doc_ids or [])}
        doc_ids.discard(page.doc_id or -1)
        if not doc_ids:
            return []
        return [
            row.id
            for row in db.query(WikiPage).all()
            if row.doc_id in doc_ids and row.id != page.id
        ]

    def generate(self, db: Session, doc_id: int) -> WikiPage:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        if not doc:
            raise ValueError("文档不存在")
        chunks = (
            db.query(Chunk)
            .filter(Chunk.doc_id == doc_id, Chunk.level == "parent")
            .order_by(Chunk.seq)
            .all()
        )
        body = "\n\n".join(chunk.content for chunk in chunks) or doc.name
        title = Path(doc.name).stem
        points = [
            re.sub(r"^#+\s*", "", line).strip()
            for line in body.splitlines()
            if line.strip().startswith("#")
        ][:12]
        entities = self._entities_for_doc(db, doc_id)

        page = db.query(WikiPage).filter(WikiPage.doc_id == doc_id).first()
        if not page:
            page = WikiPage(base_id=doc.base_id, doc_id=doc_id, title=title)
            db.add(page)
            db.flush()
        page.linked_page_ids = self._related_pages(db, page, entities)
        page.summary = re.sub(r"\s+", " ", body).strip()[:240]
        lines = [
            f"# {title}",
            "",
            "## 概述",
            "",
            page.summary or "该页面由文档自动生成。",
            "",
            "## 核心要点",
            "",
        ]
        lines.extend(f"- {point}" for point in points) or ["- 详见来源文档。"]
        lines.extend(["", "## 关键实体", ""])
        lines.extend(f"- **{node.name}**（{node.type}）" for node in entities[:12]) or [
            "- 暂未抽取到实体。"
        ]
        lines.extend(
            [
                "",
                "## 关联知识",
                "",
                "；".join(f"#{pid}" for pid in page.linked_page_ids) or "暂无跨文档关联。",
                "",
                "## 来源与版本",
                "",
                f"来源文档：{doc.name}（v{doc.version}）  ",
                f"生成方式：{'LLM Wiki 自动生成' if not page.content else '增量更新'}",
            ]
        )
        page.content = "\n".join(lines)
        page.status = "draft"
        page.source_version = doc.version
        page.version = page.version + 1
        page.review_note = "等待人工审核后发布"
        db.commit()
        db.refresh(page)
        return page

    def refresh(self, db: Session, page_id: int) -> dict:
        page = db.query(WikiPage).filter(WikiPage.id == page_id).first()
        if not page:
            raise ValueError("Wiki 页面不存在")
        doc = db.query(Document).filter(Document.id == page.doc_id).first()
        if not doc:
            return {"page_id": page_id, "updated": False, "version": page.version, "detail": "来源文档已删除"}
        if doc.version <= (page.source_version or 1):
            return {"page_id": page_id, "updated": False, "version": page.version, "detail": "源文档无新版本"}
        page.content = (
            page.content
            + f"\n\n## 增量更新 v{doc.version}\n\n源文档已更新至 v{doc.version}，请结合最新分块复核本页内容。"
        )
        page.source_version = doc.version
        page.version += 1
        page.status = "draft"
        page.review_note = "增量更新待审核"
        db.commit()
        return {"page_id": page_id, "updated": True, "version": page.version, "detail": "已追加增量章节"}

    def update(self, db: Session, page_id: int, payload: WikiUpdateIn) -> WikiPage:
        page = db.query(WikiPage).filter(WikiPage.id == page_id).first()
        if not page:
            raise ValueError("Wiki 页面不存在")
        for field in ("title", "content", "summary", "status", "review_note"):
            value = getattr(payload, field)
            if value is not None:
                setattr(page, field, value)
        if payload.status == "published":
            page.review_note = payload.review_note or "审核通过，已发布"
            page.version += 1
        db.commit()
        db.refresh(page)
        return page
