from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import (
    Chunk, Document, LearningPath, LearningProgress, LearningStep, User,
)
from app.schemas.p2 import (
    LearningPathDetailOut, LearningPathIn, LearningPathOut, LearningStepIn, LearningStepOut,
)
from app.services.enterprise import ws_id

router = APIRouter(prefix="/learning", tags=["学习路径与知识地图"])


@router.get("/paths", response_model=list[LearningPathOut])
def paths(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(LearningPath)
        .filter((LearningPath.workspace_id == ws_id(user)) | (LearningPath.workspace_id.is_(None)))
        .order_by(LearningPath.id.desc())
        .all()
    )


@router.post("/paths", response_model=LearningPathOut, status_code=201)
def create_path(
    payload: LearningPathIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = LearningPath(workspace_id=ws_id(user), created_by=user.id, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/paths/{path_id}", response_model=LearningPathDetailOut)
def get_path(
    path_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(LearningPath).filter(LearningPath.id == path_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="学习路径不存在")
    steps = (
        db.query(LearningStep)
        .filter(LearningStep.path_id == path_id)
        .order_by(LearningStep.seq.asc())
        .all()
    )
    done = 0
    enriched: list[LearningStepOut] = []
    for step in steps:
        progress = (
            db.query(LearningProgress)
            .filter(
                LearningProgress.step_id == step.id,
                LearningProgress.user_id == user.id,
            )
            .first()
        )
        completed = bool(progress and progress.completed)
        done += int(completed)
        enriched.append(LearningStepOut.model_validate({**step.__dict__, "completed": completed}))
    return LearningPathDetailOut.model_validate({**row.__dict__, "steps": enriched, "completed": done})


@router.delete("/paths/{path_id}", status_code=204)
def delete_path(
    path_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.query(LearningPath).filter(LearningPath.id == path_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="学习路径不存在")
    step_ids = [s.id for s in db.query(LearningStep).filter(LearningStep.path_id == path_id).all()]
    if step_ids:
        db.query(LearningProgress).filter(LearningProgress.step_id.in_(step_ids)).delete(synchronize_session=False)
        db.query(LearningStep).filter(LearningStep.id.in_(step_ids)).delete(synchronize_session=False)
    db.delete(row)
    db.commit()


@router.post("/paths/{path_id}/steps", response_model=LearningStepOut, status_code=201)
def add_step(
    path_id: int,
    payload: LearningStepIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.query(LearningPath).filter(LearningPath.id == path_id).first():
        raise HTTPException(status_code=404, detail="学习路径不存在")
    seq = db.query(LearningStep).filter(LearningStep.path_id == path_id).count() + 1
    row = LearningStep(path_id=path_id, seq=seq, **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.post("/steps/{step_id}/complete")
def complete_step(
    step_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    step = db.query(LearningStep).filter(LearningStep.id == step_id).first()
    if not step:
        raise HTTPException(status_code=404, detail="学习步骤不存在")
    progress = (
        db.query(LearningProgress)
        .filter(LearningProgress.step_id == step_id, LearningProgress.user_id == user.id)
        .first()
    )
    if not progress:
        progress = LearningProgress(
            path_id=step.path_id, step_id=step_id, user_id=user.id
        )
        db.add(progress)
    progress.completed = not progress.completed
    progress.completed_at = datetime.utcnow() if progress.completed else None
    db.commit()
    return {"completed": progress.completed}


@router.post("/paths/{path_id}/auto-generate")
def auto_generate(
    path_id: int,
    base_id: int | None = None,
    limit: int = 8,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    path = db.query(LearningPath).filter(LearningPath.id == path_id).first()
    if not path:
        raise HTTPException(status_code=404, detail="学习路径不存在")
    docs = (
        db.query(Document)
        .filter(Document.status == "indexed")
        .order_by(Document.updated_at.desc())
        .limit(limit)
        .all()
    )
    if base_id:
        docs = [d for d in docs if d.base_id == base_id]
    created = 0
    for doc in docs:
        chunk = db.query(Chunk).filter(Chunk.doc_id == doc.id, Chunk.level == "parent").first()
        seq = db.query(LearningStep).filter(LearningStep.path_id == path_id).count() + 1
        db.add(
            LearningStep(
                path_id=path_id,
                title=doc.name,
                doc_id=doc.id,
                chunk_id=chunk.id if chunk else None,
                seq=seq,
                note=f"建议阅读：{doc.name}",
            )
        )
        created += 1
    db.commit()
    return {"message": "已生成学习步骤", "created": created}
