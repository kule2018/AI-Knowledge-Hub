from datetime import datetime
from typing import Generator

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import decode_access_token, token_hash
from app.db.session import SessionLocal
from app.db.models import ApiKey, TokenBlacklist, User, Workspace
from app.services.api_key import verify_key
from app.services.enterprise import rate_limit_allowed


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User:
    user: User | None = None
    if x_api_key:
        key = (
            db.query(ApiKey)
            .filter(ApiKey.key_prefix == x_api_key[:12], ApiKey.revoked.is_(False))
            .first()
        )
        if not key:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API 密钥无效或已过期")
        valid_expiry = not key.expires_at or key.expires_at > datetime.utcnow()
        if not valid_expiry or not verify_key(x_api_key, key.key_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API 密钥无效或已过期")
        user = db.query(User).filter(User.id == key.user_id, User.is_active.is_(True)).first()
        key.last_used_at = datetime.utcnow()
        db.commit()
        if user:
            user.api_key_id = key.id
    elif authorization and authorization.lower().startswith("bearer "):
        raw_token = authorization.split(" ", 1)[1].strip()
        digest = token_hash(raw_token)
        if db.query(TokenBlacklist).filter(TokenBlacklist.token_hash == digest).first():
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="令牌已失效，请重新登录")
        payload = decode_access_token(raw_token)
        if not payload or not payload.get("sub"):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="令牌无效或已过期")
        user = db.query(User).filter(User.email == payload["sub"]).first()
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="缺少访问凭证")
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不可用")

    workspace_id = user.current_workspace_id or 1
    workspace = db.query(Workspace).filter(Workspace.id == workspace_id).first()
    identity = str(getattr(user, "api_key_id", None) or user.id)
    limit = workspace.rate_limit_per_minute if workspace else 120
    if not rate_limit_allowed(workspace_id, identity, limit):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="请求过于频繁，请稍后再试")
    return user
