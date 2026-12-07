from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import ApiKey, User
from app.schemas.product import ApiKeyCreatedOut, ApiKeyIn, ApiKeyOut
from app.services.api_key import generate_key
from app.services.audit import log

router = APIRouter(prefix="/api-keys", tags=["开放 API"])


@router.get("", response_model=list[ApiKeyOut])
def list_keys(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(ApiKey)
        .filter(ApiKey.user_id == user.id)
        .order_by(ApiKey.id.desc())
        .all()
    )


@router.post("", response_model=ApiKeyCreatedOut, status_code=201)
def create_key(
    payload: ApiKeyIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    raw, prefix, hashed = generate_key()
    expires = (
        datetime.utcnow() + timedelta(days=payload.expires_days)
        if payload.expires_days
        else None
    )
    key = ApiKey(
        user_id=user.id,
        name=payload.name,
        key_prefix=prefix,
        key_hash=hashed,
        scopes=payload.scopes,
        expires_at=expires,
    )
    db.add(key)
    db.flush()
    log(db, "create_api_key", user.id, "api_key", str(key.id))
    db.commit()
    db.refresh(key)
    return ApiKeyCreatedOut.model_validate(key).model_copy(update={"api_key": raw})


@router.delete("/{key_id}")
def revoke_key(
    key_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    key = (
        db.query(ApiKey)
        .filter(ApiKey.id == key_id, ApiKey.user_id == user.id)
        .first()
    )
    if not key:
        raise HTTPException(status_code=404, detail="密钥不存在")
    key.revoked = True
    log(db, "revoke_api_key", user.id, "api_key", str(key_id))
    db.commit()
    return {"message": "密钥已撤销"}
