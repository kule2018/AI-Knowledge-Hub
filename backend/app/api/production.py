from datetime import datetime, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.core.security import (
    create_access_token, create_refresh_token, decode_refresh_token, token_hash,
)
from app.db.models import (
    AlertEvent, AlertRule, ContentScan, DataDeletionRequest, FeatureFlag,
    BillingSubscription, Invoice, Order, QueryCache, RefreshToken, SecretRef, TokenBlacklist,
    User, UserGroup, UserGroupMember, Workspace,
)
from app.schemas.production import (
    AlertRuleIn, BillingCheckoutIn, ContentScanOut, DataDeletionIn,
    FeatureFlagIn, SecretIn, SubscriptionOut, UserGroupIn,
)
from app.services.alerting import evaluate_rules
from app.services.audit import log
from app.services.enterprise import ws_id
from app.services.secrets import delete_secret, list_secrets, set_secret

router = APIRouter(prefix="/production", tags=["生产化能力"])


# ---------- 认证安全 ----------

@router.post("/auth/refresh")
def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    payload = decode_refresh_token(refresh_token)
    if not payload or not payload.get("sub"):
        raise HTTPException(status_code=401, detail="刷新令牌无效")
    digest = token_hash(refresh_token)
    row = db.query(RefreshToken).filter(
        RefreshToken.token_hash == digest,
        RefreshToken.revoked.is_(False),
        RefreshToken.expires_at > datetime.utcnow(),
    ).first()
    if not row:
        raise HTTPException(status_code=401, detail="刷新令牌已失效")
    user = db.query(User).filter(User.email == payload["sub"], User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=401, detail="用户不可用")
    return {
        "access_token": create_access_token({"sub": user.email, "role": user.role}),
        "token_type": "bearer",
    }


@router.post("/auth/logout")
def logout(
    access_token: str,
    refresh_token: str = "",
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    digest = token_hash(access_token)
    from app.core.security import decode_access_token
    payload = decode_access_token(access_token) or {}
    expires_at = datetime.utcnow() + timedelta(minutes=15)
    if payload.get("exp"):
        expires_at = datetime.fromtimestamp(payload["exp"])
    if not db.query(TokenBlacklist).filter(TokenBlacklist.token_hash == digest).first():
        db.add(TokenBlacklist(token_hash=digest, expires_at=expires_at))
    if refresh_token:
        row = db.query(RefreshToken).filter(RefreshToken.token_hash == token_hash(refresh_token)).first()
        if row:
            row.revoked = True
    db.commit()
    return {"message": "已登出"}


# ---------- 密钥管理 ----------

@router.get("/secrets")
def secrets(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return list_secrets(db, ws_id(user))


@router.put("/secrets")
def save_secret(payload: SecretIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    set_secret(db, ws_id(user), payload.name, payload.value, user)
    log(db, "save_secret", user.id, "secret", payload.name)
    return {"message": "密钥已加密保存"}


@router.delete("/secrets/{name}")
def remove_secret(name: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    if not delete_secret(db, ws_id(user), name):
        raise HTTPException(status_code=404, detail="密钥不存在")
    return {"message": "密钥已删除"}


# ---------- 内容安全 ----------

@router.get("/content-scans")
def content_scans(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(ContentScan)
        .filter(ContentScan.workspace_id == ws_id(user))
        .order_by(ContentScan.id.desc())
        .limit(100)
        .all()
    )
    return [
        ContentScanOut.model_validate(row) for row in rows
    ]


# ---------- 用户组 ----------

@router.get("/user-groups")
def user_groups(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(UserGroup).filter(UserGroup.workspace_id == ws_id(user)).all()
    return [
        {
            "id": r.id, "name": r.name, "description": r.description,
            "members": [
                m.user_id for m in db.query(UserGroupMember).filter(UserGroupMember.group_id == r.id).all()
            ],
        }
        for r in rows
    ]


@router.post("/user-groups", status_code=201)
def create_group(payload: UserGroupIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = UserGroup(workspace_id=ws_id(user), **payload.model_dump(exclude={"user_ids"}))
    db.add(row)
    db.flush()
    for uid in payload.user_ids:
        db.add(UserGroupMember(group_id=row.id, user_id=uid))
    db.commit()
    return {"id": row.id, "name": row.name}


@router.put("/user-groups/{group_id}")
def update_group(group_id: int, payload: UserGroupIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(UserGroup).filter(UserGroup.id == group_id, UserGroup.workspace_id == ws_id(user)).first()
    if not row:
        raise HTTPException(status_code=404, detail="用户组不存在")
    row.name = payload.name
    row.description = payload.description
    db.query(UserGroupMember).filter(UserGroupMember.group_id == group_id).delete()
    for uid in payload.user_ids:
        db.add(UserGroupMember(group_id=group_id, user_id=uid))
    db.commit()
    return {"message": "用户组已更新"}


# ---------- 订阅计费 ----------

@router.get("/subscription", response_model=SubscriptionOut)
def subscription(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(BillingSubscription).filter(BillingSubscription.workspace_id == ws_id(user)).first()
    if not row:
        row = BillingSubscription(
            workspace_id=ws_id(user), plan="team", status="active",
            current_period_start=datetime.utcnow(),
            current_period_end=datetime.utcnow() + timedelta(days=30),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


@router.post("/billing/checkout", status_code=201)
def checkout(payload: BillingCheckoutIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    amounts = {"trial": 0, "team": 19900, "enterprise": 99900}
    order = Order(
        workspace_id=ws_id(user),
        order_no=f"OD{datetime.utcnow().strftime('%Y%m%d%H%M%S')}{user.id:04d}",
        plan=payload.plan,
        amount_cents=amounts.get(payload.plan, 19900),
        status="paid",
        paid_at=datetime.utcnow(),
    )
    db.add(order)
    db.flush()
    db.add(Invoice(
        order_id=order.id,
        invoice_no=f"INV{order.order_no[2:]}",
        amount_cents=order.amount_cents,
    ))
    sub = db.query(BillingSubscription).filter(BillingSubscription.workspace_id == ws_id(user)).first()
    if not sub:
        sub = BillingSubscription(workspace_id=ws_id(user), plan=payload.plan)
        db.add(sub)
    sub.plan = payload.plan
    sub.status = "active"
    sub.amount_cents = order.amount_cents
    sub.current_period_start = datetime.utcnow()
    sub.current_period_end = datetime.utcnow() + timedelta(days=30 if payload.period == "monthly" else 365)
    sub.cancel_at_period_end = False
    db.commit()
    log(db, "billing_checkout", user.id, "subscription", str(sub.id), {"plan": payload.plan})
    return {"order_id": order.id, "order_no": order.order_no, "plan": sub.plan}


@router.get("/billing/orders")
def orders(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(Order).filter(Order.workspace_id == ws_id(user)).order_by(Order.id.desc()).all()
    return [
        {
            "id": r.id, "order_no": r.order_no, "plan": r.plan,
            "amount_cents": r.amount_cents, "status": r.status, "paid_at": r.paid_at,
        }
        for r in rows
    ]


@router.get("/billing/invoices")
def invoices(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = (
        db.query(Invoice)
        .filter(Invoice.order_id.in_([o.id for o in db.query(Order).filter(Order.workspace_id == ws_id(user)).all()]))
        .all()
    )
    return [
        {"id": r.id, "invoice_no": r.invoice_no, "amount_cents": r.amount_cents, "status": r.status, "issued_at": r.issued_at}
        for r in rows
    ]


# ---------- SLA 告警 ----------

@router.get("/alerts/rules")
def alert_rules(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(AlertRule).filter(AlertRule.workspace_id == ws_id(user)).all()


@router.post("/alerts/rules", status_code=201)
def create_alert(payload: AlertRuleIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = AlertRule(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.get("/alerts/events")
def alert_events(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return (
        db.query(AlertEvent)
        .filter(AlertEvent.workspace_id == ws_id(user))
        .order_by(AlertEvent.id.desc())
        .limit(100)
        .all()
    )


@router.post("/alerts/evaluate")
def evaluate_alerts(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    fired = evaluate_rules(db)
    return {"fired": len(fired)}


# ---------- 问答缓存 ----------

@router.get("/cache/stats")
def cache_stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.query(QueryCache).all()
    return {
        "entries": len(rows),
        "hits": sum(r.hits or 0 for r in rows),
        "active": len([r for r in rows if not r.expires_at or r.expires_at > datetime.utcnow()]),
    }


@router.delete("/cache")
def clear_cache(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    count = db.query(QueryCache).delete()
    db.commit()
    return {"message": f"已清理 {count} 条缓存"}


# ---------- Feature Flag ----------

@router.get("/feature-flags")
def feature_flags(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return db.query(FeatureFlag).filter(
        (FeatureFlag.workspace_id == ws_id(user)) | (FeatureFlag.workspace_id.is_(None))
    ).all()


@router.post("/feature-flags", status_code=201)
def create_flag(payload: FeatureFlagIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = FeatureFlag(workspace_id=ws_id(user), **payload.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.put("/feature-flags/{flag_id}")
def update_flag(flag_id: int, payload: FeatureFlagIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.query(FeatureFlag).filter(FeatureFlag.id == flag_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="开关不存在")
    for field, value in payload.model_dump().items():
        setattr(row, field, value)
    db.commit()
    return {"message": "开关已更新"}


# ---------- 数据合规删除 ----------

@router.post("/data-deletion", status_code=201)
def request_deletion(payload: DataDeletionIn = Body(default_factory=DataDeletionIn), db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = DataDeletionRequest(
        user_id=user.id, workspace_id=ws_id(user), reason=payload.reason
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    log(db, "request_data_deletion", user.id, "user", str(user.id), {"reason": payload.reason})
    return {"id": row.id, "status": row.status}


@router.get("/data-deletion")
def deletion_requests(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = db.query(DataDeletionRequest)
    if user.role != "admin":
        query = query.filter(DataDeletionRequest.user_id == user.id)
    return query.order_by(DataDeletionRequest.id.desc()).limit(100).all()
