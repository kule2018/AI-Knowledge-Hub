from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.security import (
    create_access_token, create_refresh_token, hash_password, token_hash, verify_password,
)
from app.db.models import RefreshToken, User
from app.schemas.auth import LoginIn, RegisterIn, TokenOut, UserOut
from app.services.audit import log

router = APIRouter(prefix="/auth", tags=["认证"])


def _token_response(user: User, db: Session) -> TokenOut:
    refresh = create_refresh_token({"sub": user.email})
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash(refresh),
            expires_at=datetime.utcnow() + timedelta(days=30),
        )
    )
    db.commit()
    payload = TokenOut(
        access_token=create_access_token({"sub": user.email, "role": user.role}),
        user=UserOut.model_validate(user),
    )
    payload.refresh_token = refresh
    return payload


@router.post("/register", response_model=TokenOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="邮箱已被注册")
    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name or email.split("@")[0],
        role="member",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    log(db, "register", user.id, "user", str(user.id), {"email": email})
    db.commit()
    return _token_response(user, db)


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="邮箱或密码错误")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="账号已被禁用")
    log(db, "login", user.id, "user", str(user.id))
    db.commit()
    return _token_response(user, db)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)


@router.post("/logout")
def logout(user: User = Depends(get_current_user)):
    return {"message": "已退出登录"}
