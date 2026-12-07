import itertools
import re
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Document, GraphEdge, GraphNode

ENTITY_TYPES: dict[str, str] = {
    "RAG": "技术", "BM25": "技术", "RRF": "技术", "Reranker": "技术",
    "Embedding": "技术", "Hybrid Search": "技术", "Multi-Agent": "技术",
    "BGE-M3": "模型", "BGE Reranker": "模型", "DeepSeek": "模型", "Qwen": "模型",
    "LangGraph": "框架", "LangSmith": "框架", "Celery": "框架", "FastAPI": "框架",
    "Vue3": "框架", "Neo4j": "数据库", "Milvus": "数据库", "pgvector": "数据库",
    "PostgreSQL": "数据库", "Elasticsearch": "数据库", "Redis": "数据库",
    "MinIO": "存储", "Docling": "工具", "PaddleOCR": "工具",
    "知识库": "概念", "文档": "概念", "分块": "概念", "权限": "概念",
    "检索": "概念", "知识图谱": "概念", "LLM Wiki": "概念", "智能问答": "概念",
}


class GraphService:
    def _entities(self, text: str) -> list[tuple[str, str]]:
        found: dict[str, str] = {}
        lowered = text.lower()
        for name, kind in ENTITY_TYPES.items():
            count = lowered.count(name.lower())
            if count:
                found[name] = kind
        for match in re.findall(r"[#《「\[]([^\n#》」\]]{2,24})[》」\]]", text):
            term = match.strip()
            if 2 <= len(term) <= 24:
                found.setdefault(term, "主题")
        for line in text.splitlines():
            if line.startswith("#"):
                title = re.sub(r"^#+\s*", "", line).strip()
                if 2 <= len(title) <= 40:
                    found.setdefault(title, "主题")
        return list(found.items())[:60]

    def extract_from_document(self, db: Session, doc_id: int, text: str) -> dict[str, Any]:
        entities = self._entities(text)
        doc = db.query(Document).filter(Document.id == doc_id).first()
        name_to_id: dict[str, int] = {}
        for name, kind in entities:
            node = db.query(GraphNode).filter(GraphNode.name == name).first()
            if not node:
                node = GraphNode(name=name, type=kind, description="", doc_ids=[], mentions=0)
                db.add(node)
                db.flush()
            doc_ids = list(node.doc_ids or [])
            if doc_id not in doc_ids:
                doc_ids.append(doc_id)
            node.doc_ids = doc_ids
            node.mentions = (node.mentions or 0) + max(1, text.lower().count(name.lower()))
            db.flush()
            name_to_id[name] = node.id

        edge_counts: dict[tuple[int, int], int] = {}
        windows = [text[i : i + 800] for i in range(0, len(text), 600)]
        for window in windows:
            local = [name_to_id[name] for name, _ in entities if name.lower() in window.lower()]
            for left, right in itertools.combinations(sorted(set(local)), 2):
                edge_counts[(left, right)] = edge_counts.get((left, right), 0) + 1
        for (left, right), weight in edge_counts.items():
            edge = (
                db.query(GraphEdge)
                .filter(GraphEdge.source_id == left, GraphEdge.target_id == right)
                .first()
            )
            if not edge:
                edge = GraphEdge(
                    source_id=left, target_id=right, relation="共现", weight=0, doc_ids=[]
                )
                db.add(edge)
            edge.weight = float((edge.weight or 0) + weight)
            doc_ids = list(edge.doc_ids or [])
            if doc_id not in doc_ids:
                doc_ids.append(doc_id)
            edge.doc_ids = doc_ids
        db.commit()
        self._sync_neo4j(db, doc_id, entities)
        return {"nodes": len(entities), "edges": len(edge_counts), "document": doc.name if doc else ""}

    def _sync_neo4j(self, db: Session, doc_id: int, entities: list[tuple[str, str]]) -> None:
        if not settings.NEO4J_URI:
            return
        try:
            from neo4j import GraphDatabase

            driver = GraphDatabase.driver(
                settings.NEO4J_URI, auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD)
            )
            with driver.session() as session:
                for name, kind in entities:
                    session.run(
                        "MERGE (n:Entity {name:$name}) SET n.type=$type, n.doc_id=$doc_id",
                        name=name, type=kind, doc_id=doc_id,
                    )
            driver.close()
        except Exception:
            pass

    def overview(self, db: Session, limit: int = 200) -> dict[str, Any]:
        nodes = db.query(GraphNode).order_by(GraphNode.mentions.desc()).limit(limit).all()
        ids = {node.id for node in nodes}
        edges = [
            edge
            for edge in db.query(GraphEdge).all()
            if edge.source_id in ids and edge.target_id in ids
        ]
        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "entity_count": db.query(GraphNode).count(),
                "relation_count": db.query(GraphEdge).count(),
                "document_count": db.query(Document).count(),
            },
        }

    def query(self, db: Session, entity: str, depth: int = 1) -> dict[str, Any]:
        node = db.query(GraphNode).filter(GraphNode.name.like(f"%{entity}%")).first()
        if not node:
            return {"nodes": [], "edges": []}
        selected = {node.id}
        for _ in range(max(1, depth)):
            related = (
                db.query(GraphEdge)
                .filter(
                    (GraphEdge.source_id.in_(selected))
                    | (GraphEdge.target_id.in_(selected))
                )
                .all()
            )
            for edge in related:
                selected.add(edge.source_id)
                selected.add(edge.target_id)
        nodes = db.query(GraphNode).filter(GraphNode.id.in_(selected)).all()
        edges = [
            edge
            for edge in db.query(GraphEdge).all()
            if edge.source_id in selected and edge.target_id in selected
        ]
        return {"nodes": nodes, "edges": edges}
