import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import QueryLog, User
from app.schemas.rag import PipelineStageOut, QueryIn, QueryOut, SearchIn, SearchOut
from app.services.acl import can_access
from app.services.enterprise import dlp_check, record_usage, ws_id
from app.services.query_cache import get_cached, set_cached
from app.services.retrieval import RetrievalService, pipeline_config

router = APIRouter(prefix="/rag", tags=["RAG 引擎"])


@router.post("/query", response_model=QueryOut)
def query(payload: QueryIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not can_access(db, user, payload.base_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该知识库")
    workspace_id = ws_id(user)
    question, blocked = dlp_check(db, workspace_id, payload.question)
    if blocked:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="问题命中敏感内容拦截规则")

    cached = get_cached(db, question, payload.base_id)
    if cached and not payload.use_rewrite:
        return {
            "answer": cached["answer"], "sources": cached["sources"],
            "rewritten_queries": [], "pipeline": [], "trace_id": "cache", "demo": False,
        }

    started = time.perf_counter()
    result = RetrievalService(db).query(
        question,
        base_id=payload.base_id,
        top_k=payload.top_k,
        use_rewrite=payload.use_rewrite,
        use_rerank=payload.use_rerank,
        expand_parent=payload.expand_parent,
    )
    answer, _ = dlp_check(db, workspace_id, result["answer"])
    result["answer"] = answer
    latency = int((time.perf_counter() - started) * 1000)
    set_cached(db, question, answer, result["sources"], payload.base_id)
    db.add(
        QueryLog(
            user_id=user.id,
            base_id=payload.base_id,
            question=payload.question,
            answer_preview=result["answer"][:240],
            trace_id=result["trace_id"],
            latency_ms=latency,
            source_count=len(result["sources"]),
        )
    )
    db.commit()
    tokens_in = len(question) // 2 + sum(len(str(s.get("content", ""))) for s in result["sources"]) // 2
    tokens_out = len(answer) // 2
    record_usage(
        db, workspace_id, user.id, "/rag/query", tokens_in, tokens_out, latency,
        getattr(user, "api_key_id", None),
    )
    return result


@router.post("/search", response_model=SearchOut)
def search(payload: SearchIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not can_access(db, user, payload.base_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问该知识库")
    found = RetrievalService(db).search(
        payload.query, base_id=payload.base_id, top_k=payload.top_k
    )
    return {"results": found["results"], "pipeline": found["pipeline"]}


@router.get("/pipeline", response_model=list[PipelineStageOut])
def pipeline(user: User = Depends(get_current_user)):
    return pipeline_config()
