from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.api.deps import get_current_user, get_db
from app.core.config import settings
from app.db.models import User

router = APIRouter(prefix="/settings", tags=["系统配置"])


@router.get("")
def runtime_settings(user: User = Depends(get_current_user)):
    return {
        "app_name": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "demo_mode": settings.DEMO_MODE,
        "storage_backend": settings.STORAGE_BACKEND,
        "vector_backend": settings.VECTOR_BACKEND,
        "lexical_backend": "elasticsearch" if settings.ELASTICSEARCH_URL else "local-bm25",
        "embedding_provider": settings.EMBEDDING_PROVIDER,
        "embedding_model": settings.EMBEDDING_MODEL,
        "reranker_provider": settings.RERANKER_PROVIDER,
        "reranker_model": settings.RERANKER_MODEL,
        "llm_provider": settings.LLM_PROVIDER,
        "llm_model": settings.LLM_MODEL,
        "use_celery": settings.USE_CELERY,
        "langgraph": settings.LANGGRAPH_ENABLED,
        "langsmith": settings.LANGSMITH_TRACING,
        "neo4j": bool(settings.NEO4J_URI),
        "top_k": settings.TOP_K,
        "rrf_k": settings.RRF_K,
        "chunk_size": settings.CHUNK_SIZE,
        "child_chunk_size": settings.CHILD_CHUNK_SIZE,
        "demo_seed": settings.DEMO_SEED,
    }


@router.get("/health")
def health(db=Depends(get_db), user: User = Depends(get_current_user)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "database": "ok" if db_ok else "error",
        "redis": "configured" if settings.REDIS_URL else "disabled",
        "celery": "enabled" if settings.USE_CELERY else "local-thread-pool",
        "elasticsearch": "enabled" if settings.ELASTICSEARCH_URL else "local-bm25",
        "vector": settings.VECTOR_BACKEND,
        "object_storage": settings.STORAGE_BACKEND,
        "graph": "neo4j" if settings.NEO4J_URI else "sql-store",
        "agent": "langgraph" if settings.LANGGRAPH_ENABLED else "sequential",
    }
