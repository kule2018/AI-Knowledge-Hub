import uuid
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="khub-task")


def run_task(name: str, *args) -> None:
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        if name == "process_document":
            from app.services.ingestion import process_document

            process_document(db, args[0])
        elif name == "generate_wiki":
            from app.services.wiki import WikiService

            WikiService().generate(db, args[0])
        elif name == "refresh_wiki":
            from app.services.wiki import WikiService

            WikiService().refresh(db, args[0])
        elif name == "extract_graph":
            from app.services.graph import GraphService
            from app.db.models import Document

            doc = db.query(Document).filter(Document.id == args[0]).first()
            if doc:
                GraphService().extract_from_document(db, doc.id, " ".join(c.content for c in doc.chunks))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def enqueue(name: str, *args) -> str:
    if settings.USE_CELERY:
        from app.workers.celery_app import celery_app

        result = celery_app.send_task(f"khub.{name}", args=list(args))
        return result.id
    _executor.submit(run_task, name, *args)
    return f"local-{uuid.uuid4().hex[:12]}"
