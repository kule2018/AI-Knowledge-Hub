import time

from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models import Document, EvalCase, EvalDataset, EvalRun
from app.services.retrieval import RetrievalService


def run_dataset(db: Session, dataset_id: int, base_id: int | None, user_id: int | None) -> EvalRun:
    dataset = db.query(EvalDataset).filter(EvalDataset.id == dataset_id).first()
    if not dataset:
        raise ValueError("评测集不存在")
    cases = db.query(EvalCase).filter(EvalCase.dataset_id == dataset_id).all()
    run = EvalRun(
        dataset_id=dataset_id,
        base_id=base_id or dataset.base_id,
        status="running",
        total=len(cases),
        created_by=user_id,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    retrieval = RetrievalService(db)
    details: list[dict] = []
    hits = 0
    reciprocal = 0.0
    latencies: list[int] = []
    for case in cases:
        started = time.perf_counter()
        found = retrieval.search(
            case.question, base_id=run.base_id, top_k=settings.TOP_K, use_rerank=True
        )
        elapsed = int((time.perf_counter() - started) * 1000)
        latencies.append(elapsed)
        expected = set(case.expected_doc_ids or [])
        retrieved = [item["doc_id"] for item in found["results"]]
        matched = [index for index, doc_id in enumerate(retrieved, start=1) if doc_id in expected]
        hit = bool(matched)
        hits += int(hit)
        reciprocal += 1.0 / matched[0] if matched else 0.0
        details.append(
            {
                "question": case.question,
                "expected_doc_ids": case.expected_doc_ids or [],
                "retrieved_doc_ids": retrieved,
                "hit": hit,
                "rank": matched[0] if matched else None,
                "latency_ms": elapsed,
            }
        )
    run.recall_at_k = round(hits / len(cases), 4) if cases else 0.0
    run.mrr = round(reciprocal / len(cases), 4) if cases else 0.0
    run.avg_latency_ms = int(sum(latencies) / len(latencies)) if latencies else 0
    run.details = details
    run.status = "completed"
    db.commit()
    db.refresh(run)
    return run
