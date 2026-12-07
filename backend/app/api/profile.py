from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.security import hash_password, verify_password
from app.db.models import AuditLog, User
from app.schemas.knowledge import AuditLogOut
from app.schemas.product import PasswordIn, PreferencesIn, ProfileIn

router = APIRouter(prefix="/profile", tags=["个人中心"])


@router.get("")
def profile(user: User = Depends(get_current_user)):
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "department_id": user.department_id,
        "preferences": user.preferences or {},
    }


@router.patch("")
def update_profile(
    payload: ProfileIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.display_name is not None:
        user.display_name = payload.display_name
    if payload.email:
        exists = db.query(User).filter(User.email == payload.email, User.id != user.id).first()
        if exists:
            raise HTTPException(status_code=400, detail="邮箱已被使用")
        user.email = payload.email
    db.commit()
    return {"message": "资料已更新"}


@router.post("/password")
def change_password(
    payload: PasswordIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not verify_password(payload.old_password, user.password_hash):
        raise HTTPException(status_code=400, detail="原密码错误")
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "密码已修改，请使用新密码登录"}


@router.patch("/preferences")
def update_preferences(
    payload: PreferencesIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    user.preferences = payload.preferences
    db.commit()
    return {"preferences": user.preferences}


@router.get("/audit-logs", response_model=list[AuditLogOut])
def my_audit_logs(
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        db.query(AuditLog)
        .filter(AuditLog.user_id == user.id)
        .order_by(AuditLog.id.desc())
        .limit(limit)
        .all()
    )
