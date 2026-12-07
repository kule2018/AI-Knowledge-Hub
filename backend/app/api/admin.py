from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import Department, KnowledgeBase, User
from app.schemas.business import (
    ACLUpdateIn,
    DepartmentCreate,
    DepartmentOut,
    UserAdminOut,
    UserUpdateIn,
)
from app.services.audit import log

router = APIRouter(prefix="/admin", tags=["组织与权限"])


def _require_admin(user: User) -> None:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")


@router.get("/departments", response_model=list[DepartmentOut])
def departments(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return db.query(Department).order_by(Department.id).all()


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    if db.query(Department).filter(Department.name == payload.name).first():
        raise HTTPException(status_code=400, detail="部门名称已存在")
    item = Department(
        name=payload.name, parent_id=payload.parent_id, description=payload.description
    )
    db.add(item)
    db.flush()
    log(db, "create_department", user.id, "department", str(item.id))
    db.commit()
    db.refresh(item)
    return item


@router.get("/users", response_model=list[UserAdminOut])
def users(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    return db.query(User).order_by(User.id).all()


@router.patch("/users/{user_id}", response_model=UserAdminOut)
def update_user(
    user_id: int,
    payload: UserUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在")
    for field in ("role", "department_id", "is_active"):
        value = getattr(payload, field)
        if value is not None:
            setattr(target, field, value)
    log(
        db, "update_user", user.id, "user", str(user_id),
        {"role": target.role, "department_id": target.department_id},
    )
    db.commit()
    db.refresh(target)
    return target


@router.patch("/knowledge-bases/{base_id}/acl", response_model=dict)
def update_acl(
    base_id: int,
    payload: ACLUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    _require_admin(user)
    base = db.query(KnowledgeBase).filter(KnowledgeBase.id == base_id).first()
    if not base:
        raise HTTPException(status_code=404, detail="知识库不存在")
    base.acl = payload.acl
    log(db, "update_acl", user.id, "knowledge_base", str(base_id), {"acl": payload.acl})
    db.commit()
    return {"id": base_id, "acl": base.acl}
