from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import EvalCase, EvalDataset, EvalRun, Feedback, QueryLog, User
from app.schemas.product import (
    EvalCaseIn,
    EvalCaseOut,
    EvalDatasetIn,
    EvalDatasetOut,
    EvalRunOut,
)
from app.services.audit import log
from app.services.eval import run_dataset

router = APIRouter(prefix="/eval", tags=["RAG 评测"])


@router.get("/datasets", response_model=list[EvalDatasetOut])
def datasets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(EvalDataset).order_by(EvalDataset.id.desc()).all()


@router.post("/datasets", response_model=EvalDatasetOut, status_code=201)
def create_dataset(
    payload: EvalDatasetIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    dataset = EvalDataset(**payload.model_dump(), created_by=user.id)
    db.add(dataset)
    db.flush()
    log(db, "create_eval_dataset", user.id, "eval_dataset", str(dataset.id))
    db.commit()
    db.refresh(dataset)
    return dataset


@router.get("/datasets/{dataset_id}/cases", response_model=list[EvalCaseOut])
def cases(
    dataset_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(EvalCase).filter(EvalCase.dataset_id == dataset_id).all()


@router.post("/datasets/{dataset_id}/cases", response_model=EvalCaseOut, status_code=201)
def add_case(
    dataset_id: int,
    payload: EvalCaseIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.query(EvalDataset).filter(EvalDataset.id == dataset_id).first():
        raise HTTPException(status_code=404, detail="评测集不存在")
    case = EvalCase(dataset_id=dataset_id, **payload.model_dump())
    db.add(case)
    db.commit()
    db.refresh(case)
    return case


@router.delete("/cases/{case_id}")
def delete_case(
    case_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(EvalCase).filter(EvalCase.id == case_id).delete()
    db.commit()
    return {"message": "用例已删除"}


@router.post("/datasets/{dataset_id}/import-feedback")
def import_feedback(
    dataset_id: int,
    min_rating: int = 3,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.query(EvalDataset).filter(EvalDataset.id == dataset_id).first():
        raise HTTPException(status_code=404, detail="评测集不存在")
    rows = (
        db.query(Feedback)
        .filter(Feedback.rating <= min_rating)
        .order_by(Feedback.id.desc())
        .limit(limit)
        .all()
    )
    added = 0
    for row in rows:
        exists = db.query(EvalCase).filter(
            EvalCase.dataset_id == dataset_id, EvalCase.question == row.question
        ).first()
        if exists:
            continue
        doc_ids: list[int] = []
        if row.query_log_id:
            log_row = db.query(QueryLog).filter(QueryLog.id == row.query_log_id).first()
            if log_row and log_row.base_id:
                from app.db.models import Document

                doc_ids = [
                    d.id
                    for d in db.query(Document).filter(Document.base_id == log_row.base_id).limit(3).all()
                ]
        db.add(
            EvalCase(
                dataset_id=dataset_id,
                question=row.question,
                expected_answer=row.correct_answer or "",
                expected_doc_ids=doc_ids,
            )
        )
        added += 1
    db.commit()
    log(db, "import_feedback_eval", user.id, "eval_dataset", str(dataset_id), {"added": added})
    return {"message": "导入完成", "added": added}


@router.post("/datasets/{dataset_id}/run", response_model=EvalRunOut)
def run_eval(
    dataset_id: int,
    base_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return run_dataset(db, dataset_id, base_id, user.id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/runs", response_model=list[EvalRunOut])
def runs(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(EvalRun).order_by(EvalRun.id.desc()).limit(50).all()


@router.get("/runs/{run_id}", response_model=EvalRunOut)
def get_run(
    run_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    run = db.query(EvalRun).filter(EvalRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="评测记录不存在")
    return run
