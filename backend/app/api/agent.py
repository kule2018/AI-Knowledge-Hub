from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import AgentRun, Checkpoint, User
from app.schemas.agent import AgentRunIn, AgentRunOut, ApprovalIn, ToolCreateIn, ToolOut
from app.services.agent import AgentService, tool_registry

router = APIRouter(prefix="/agent", tags=["Agent 运行时"])


@router.post("/runs", response_model=AgentRunOut, status_code=201)
def create_run(
    payload: AgentRunIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return AgentService().run(db, user.id, payload)


@router.get("/runs", response_model=list[AgentRunOut])
def list_runs(
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(AgentRun).order_by(AgentRun.id.desc()).limit(limit).all()


@router.get("/runs/{run_id}", response_model=AgentRunOut)
def get_run(
    run_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="运行记录不存在")
    return run


@router.get("/runs/{run_id}/checkpoints")
def checkpoints(
    run_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = (
        db.query(Checkpoint)
        .filter(Checkpoint.run_id == run_id)
        .order_by(Checkpoint.id)
        .all()
    )
    return [
        {"id": row.id, "node": row.node, "state": row.state, "created_at": row.created_at}
        for row in rows
    ]


@router.post("/runs/{run_id}/approve", response_model=AgentRunOut)
def approve(
    run_id: int,
    payload: ApprovalIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    try:
        return AgentService().approve(db, run_id, payload.approved, payload.comment)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/tools", response_model=list[ToolOut])
def tools(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from app.services.enterprise import ws_id

    return tool_registry.list(db, ws_id(user))


@router.post("/tools", response_model=ToolOut, status_code=201)
def register_tool(
    payload: ToolCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return tool_registry.register(payload)
