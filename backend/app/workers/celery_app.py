from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "knowledge-hub",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)
celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=True,
)


@celery_app.task(name="khub.process_document")
def process_document_task(doc_id: int):
    from app.services.tasks import run_task

    run_task("process_document", doc_id)


@celery_app.task(name="khub.generate_wiki")
def generate_wiki_task(doc_id: int):
    from app.services.tasks import run_task

    run_task("generate_wiki", doc_id)


@celery_app.task(name="khub.refresh_wiki")
def refresh_wiki_task(page_id: int):
    from app.services.tasks import run_task

    run_task("refresh_wiki", page_id)


@celery_app.task(name="khub.extract_graph")
def extract_graph_task(doc_id: int):
    from app.services.tasks import run_task

    run_task("extract_graph", doc_id)
