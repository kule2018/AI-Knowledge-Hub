from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    APP_NAME: str = "Enterprise AI Knowledge Hub"
    ENVIRONMENT: str = "development"
    DEMO_MODE: bool = True
    DEMO_SEED: bool = True
    API_PREFIX: str = "/api/v1"
    SECRET_KEY: str = "dev-only-secret-change-me"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    CORS_ORIGINS: str = "*"

    DATABASE_URL: str = f"sqlite:///{BASE_DIR / 'data' / 'knowledge_hub.db'}"
    REDIS_URL: str = "redis://localhost:6379/0"
    USE_CELERY: bool = False
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    STORAGE_BACKEND: str = "local"
    STORAGE_DIR: str = str(BASE_DIR / "data" / "storage")
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "knowledge-hub"
    MINIO_SECURE: bool = False

    VECTOR_BACKEND: str = "memory"
    ELASTICSEARCH_URL: str = ""
    TOP_K: int = 5
    RRF_K: int = 60
    QUERY_EXPANSIONS: int = 3
    CHUNK_SIZE: int = 2400
    CHILD_CHUNK_SIZE: int = 500
    CHILD_OVERLAP: int = 80

    MILVUS_URI: str = "http://localhost:19530"
    MILVUS_COLLECTION: str = "knowledge_chunks"

    EMBEDDING_PROVIDER: str = "demo"
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DIM: int = 1024
    EMBEDDING_API_BASE: str = ""
    EMBEDDING_API_KEY: str = ""
    RERANKER_PROVIDER: str = "none"
    RERANKER_MODEL: str = "BAAI/bge-reranker-base"
    RERANKER_API_BASE: str = ""
    RERANKER_API_KEY: str = ""

    LLM_PROVIDER: str = "demo"
    LLM_BASE_URL: str = "https://api.deepseek.com/v1"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "deepseek-chat"

    VISION_PROVIDER: str = "auto"
    VISION_BASE_URL: str = "https://api.openai.com/v1"
    VISION_API_KEY: str = ""
    VISION_MODEL: str = "gpt-4o-mini"
    VISION_MAX_SIZE: int = 2048
    VISION_DETAIL: str = "auto"

    NEO4J_URI: str = ""
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = ""
    LANGGRAPH_ENABLED: bool = False
    LANGSMITH_TRACING: bool = False

    SCHEDULER_ENABLED: bool = True
    DEFAULT_RATE_LIMIT_PER_MINUTE: int = 120
    CONNECTOR_SYNC_INTERVAL: int = 60
    DLP_ENABLED: bool = True

    AUTO_WIKI: bool = False
    REQUIRE_DOC_REVIEW: bool = True
    DOCLING_ENABLED: bool = False
    PADDLEOCR_ENABLED: bool = False

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
