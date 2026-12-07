from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text

from app.api.router import router
from app.core.config import BASE_DIR, settings
from app.db.models import Base
from app.db.session import SessionLocal, engine
from app.seed import seed_demo
from app.services.lexical import get_lexical
from app.services.scheduler import start_scheduler
from app.services.vector import get_vector_store


def _ensure_columns(table: str, definitions: dict[str, str]) -> None:
    if table not in inspect(engine).get_table_names():
        return
    existing = {column["name"] for column in inspect(engine).get_columns(table)}
    for name, column_type in definitions.items():
        if name not in existing:
            with engine.begin() as connection:
                connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {column_type}"))


def _migrate_legacy_columns() -> None:
    _ensure_columns(
        "users",
        {"department_id": "INTEGER", "preferences": "JSON", "current_workspace_id": "INTEGER"},
    )
    _ensure_columns(
        "documents",
        {
            "review_status": "VARCHAR(24) DEFAULT 'approved'",
            "reviewer_id": "INTEGER",
            "review_note": "TEXT",
            "submitted_at": "DATETIME",
            "reviewed_at": "DATETIME",
            "category_id": "INTEGER",
            "tags": "JSON",
            "owner_id": "INTEGER",
            "expires_at": "DATETIME",
            "last_accessed_at": "DATETIME",
            "lifecycle_status": "VARCHAR(24) DEFAULT 'active'",
        },
    )
    for table in (
        "knowledge_bases", "departments", "categories", "tags",
        "api_keys", "notifications", "graph_nodes", "graph_edges",
        "documents",
    ):
        _ensure_columns(table, {"workspace_id": "INTEGER DEFAULT 1"})
    _ensure_columns(
        "chunks",
        {
            "page_no": "INTEGER",
            "content_type": "VARCHAR(16) DEFAULT 'text'",
            "bbox": "JSON",
        },
    )
    _ensure_columns("webhook_deliveries", {"error": "TEXT"})


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path(settings.STORAGE_DIR).mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    _migrate_legacy_columns()
    if settings.DEMO_SEED:
        with SessionLocal() as db:
            seed_demo(db)
    with SessionLocal() as db:
        get_lexical(db)
        get_vector_store(db)
    start_scheduler()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version="2.0.0",
    description="企业级 Advanced RAG + LLM Wiki 知识中台",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix=settings.API_PREFIX)


@app.get("/health")
def root_health():
    return {"status": "ok", "app": settings.APP_NAME, "version": "2.0.0"}


class SPAStaticFiles(StaticFiles):
    """静态资源直接返回；Vue Router 的子路由回退到 index.html。"""

    def lookup_path(self, path: str):
        full_path, stat_result = super().lookup_path(path)
        if stat_result is None and self._is_spa_route(path):
            return super().lookup_path("index.html")
        return full_path, stat_result

    @staticmethod
    def _is_spa_route(path: str) -> bool:
        normalized = path.rstrip("/")
        if normalized == "api" or normalized.startswith("api/"):
            return False
        if normalized in {"docs", "redoc", "openapi.json"}:
            return False
        return not Path(normalized).suffix


frontend_dist = BASE_DIR.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", SPAStaticFiles(directory=frontend_dist, html=True), name="frontend")
