import time
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Chunk, Document
from app.services.embeddings import get_embedder
from app.services.lexical import get_lexical
from app.services.llm import get_llm
from app.services.query_rewrite import rewrite
from app.services.reranker import get_reranker
from app.services.vector import get_vector_store

STAGE_LABELS = {
    "query_rewrite": "查询改写",
    "hybrid_search": "混合检索",
    "rrf": "加权 RRF",
    "rerank": "Reranker 精排",
    "parent_expand": "Parent 回填",
    "llm_generate": "LLM 生成",
}


def _stage(pipeline: list[dict], key: str, detail: str, started: float) -> None:
    pipeline.append(
        {
            "name": key,
            "label": STAGE_LABELS.get(key, key),
            "detail": detail,
            "elapsed_ms": max(0, int((time.perf_counter() - started) * 1000)),
        }
    )


class RetrievalService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.lexical = get_lexical(db)
        self.vector = get_vector_store(db)
        self.embedder = get_embedder()
        self.reranker = get_reranker()

    def search(
        self,
        question: str,
        base_id: int | None = None,
        top_k: int | None = None,
        use_rewrite: bool = True,
        use_rerank: bool = True,
        expand_parent: bool = False,
    ) -> dict:
        top_k = top_k or settings.TOP_K
        pipeline: list[dict] = []
        started = time.perf_counter()
        queries = rewrite(question) if use_rewrite else [question]
        _stage(pipeline, "query_rewrite", f"生成 {len(queries)} 条检索查询", started)

        started = time.perf_counter()
        vectors = self.embedder.embed(queries)
        fused: dict[int, float] = {}
        for query, vector in zip(queries, vectors):
            for ranked in (
                self.lexical.search(query, top_k * 6),
                self.vector.search(vector, top_k * 6, base_id),
            ):
                for rank, (chunk_id, _) in enumerate(ranked, start=1):
                    fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (settings.RRF_K + rank)
        _stage(
            pipeline,
            "hybrid_search",
            f"BM25 + 向量召回，候选 {len(fused)} 个，Embedding {settings.EMBEDDING_MODEL}",
            started,
        )

        started = time.perf_counter()
        ordered = sorted(fused.items(), key=lambda item: item[1], reverse=True)[: top_k * 3]
        _stage(pipeline, "rrf", f"RRF k={settings.RRF_K}，融合后 {len(ordered)} 个候选", started)

        if not ordered:
            return {"results": [], "pipeline": pipeline, "rewritten_queries": queries}

        chunk_ids = [cid for cid, _ in ordered]
        chunks = {c.id: c for c in self.db.query(Chunk).filter(Chunk.id.in_(chunk_ids)).all()}
        doc_ids = {c.doc_id for c in chunks.values()}
        doc_names = {
            d.id: d.name
            for d in self.db.query(Document).filter(Document.id.in_(doc_ids)).all()
        }

        started = time.perf_counter()
        candidates = [
            (cid, chunks[cid].content, score)
            for cid, score in ordered
            if cid in chunks and (base_id is None or chunks[cid].base_id == base_id)
        ]
        if use_rerank:
            reranked = dict(self.reranker.rerank(question, candidates))
            candidates = [
                (cid, text, reranked.get(cid, score)) for cid, text, score in candidates
            ]
            candidates.sort(key=lambda item: item[2], reverse=True)
        _stage(pipeline, "rerank", f"{settings.RERANKER_PROVIDER} 精排 {len(candidates)} 个候选", started)

        started = time.perf_counter()
        parent_map: dict[int, Chunk] = {}
        if expand_parent:
            parent_ids = {
                chunks[cid].parent_id
                for cid, _, _ in candidates
                if chunks[cid].parent_id
            }
            if parent_ids:
                parent_map = {
                    c.id: c
                    for c in self.db.query(Chunk).filter(Chunk.id.in_(parent_ids)).all()
                }
        _stage(pipeline, "parent_expand", f"回填 {len(parent_map)} 个父块（约 {settings.CHUNK_SIZE} 字）", started)

        results: list[dict] = []
        for chunk_id, text, score in candidates[:top_k]:
            chunk = chunks[chunk_id]
            parent = parent_map.get(chunk.parent_id) if chunk.parent_id else None
            results.append(
                {
                    "chunk_id": chunk_id,
                    "doc_id": chunk.doc_id,
                    "doc_name": doc_names.get(chunk.doc_id, ""),
                    "seq": chunk.seq,
                    "score": round(float(score), 6),
                    "content": parent.content if parent else text,
                    "base_id": chunk.base_id,
                    "page_no": chunk.page_no or (parent.page_no if parent else None),
                    "content_type": chunk.content_type or "text",
                    "bbox": chunk.bbox or (parent.bbox if parent else None),
                }
            )
        return {
            "results": results,
            "pipeline": pipeline,
            "rewritten_queries": queries,
        }

    def query(
        self,
        question: str,
        base_id: int | None = None,
        top_k: int | None = None,
        use_rewrite: bool = True,
        use_rerank: bool = True,
        expand_parent: bool = True,
        history: list[dict] | None = None,
    ) -> dict:
        found = self.search(
            question,
            base_id=base_id,
            top_k=top_k,
            use_rewrite=use_rewrite,
            use_rerank=use_rerank,
            expand_parent=expand_parent,
        )
        context = "\n\n".join(
            f"【资料{idx}】来源：{item['doc_name']}\n{item['content']}"
            for idx, item in enumerate(found["results"], start=1)
        )
        messages = [
            {
                "role": "system",
                "content": (
                    "你是企业知识助手。仅依据下方资料回答问题，引用资料编号，"
                    "如果资料不足请明确说明。回答使用简体中文 Markdown。\n\n" + context
                ),
            },
        ]
        for item in history or []:
            messages.append({"role": "user", "content": str(item.get("question", ""))})
            messages.append({"role": "assistant", "content": str(item.get("answer", ""))})
        messages.append({"role": "user", "content": question})
        started = time.perf_counter()
        answer = get_llm().chat(messages)
        _stage(found["pipeline"], "llm_generate", f"{settings.LLM_MODEL}", started)
        return {
            "answer": answer,
            "sources": found["results"],
            "rewritten_queries": found["rewritten_queries"],
            "pipeline": found["pipeline"],
            "trace_id": uuid.uuid4().hex[:12],
            "demo": settings.LLM_PROVIDER.lower() == "demo" or not settings.LLM_API_KEY,
        }


def pipeline_config() -> list[dict]:
    return [
        {"key": "query_rewrite", "label": "查询改写", "description": "多查询扩展 × 3", "config": f"{settings.QUERY_EXPANSIONS} 条", "enabled": True},
        {"key": "hybrid_search", "label": "混合检索", "description": "BM25 + 向量 Top-30", "config": f"Top-{settings.TOP_K * 6}", "enabled": True},
        {"key": "rrf", "label": "加权 RRF", "description": "倒数排名融合", "config": f"r/k = {settings.RRF_K}", "enabled": True},
        {"key": "rerank", "label": "Reranker 精排", "description": "BGE Reranker 重排序", "config": settings.RERANKER_PROVIDER, "enabled": settings.RERANKER_PROVIDER != "none"},
        {"key": "parent_expand", "label": "Parent 回填", "description": "父子块上下文扩展", "config": f"父块 {settings.CHUNK_SIZE} 字", "enabled": True},
        {"key": "llm_generate", "label": "LLM 生成", "description": "带引用的答案生成", "config": settings.LLM_MODEL, "enabled": True},
    ]
