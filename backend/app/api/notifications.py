from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import KnowledgeBase, Notification, Subscription, User
from app.schemas.business import NotificationOut, SubscriptionOut

router = APIRouter(prefix="/notifications", tags=["订阅与通知"])


class SubscriptionIn(BaseModel):
    base_id: int


@router.get("/subscriptions", response_model=list[SubscriptionOut])
def subscriptions(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return (
        db.query(Subscription)
        .filter(Subscription.user_id == user.id)
        .order_by(Subscription.id.desc())
        .all()
    )


@router.post("/subscriptions", response_model=SubscriptionOut, status_code=201)
def subscribe(
    payload: SubscriptionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not db.query(KnowledgeBase).filter(KnowledgeBase.id == payload.base_id).first():
        raise HTTPException(status_code=404, detail="知识库不存在")
    existing = (
        db.query(Subscription)
        .filter(Subscription.user_id == user.id, Subscription.base_id == payload.base_id)
        .first()
    )
    if existing:
        return existing
    item = Subscription(user_id=user.id, base_id=payload.base_id)
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


@router.delete("/subscriptions/{base_id}")
def unsubscribe(
    base_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(Subscription).filter(
        Subscription.user_id == user.id, Subscription.base_id == base_id
    ).delete()
    db.commit()
    return {"message": "已取消订阅"}


@router.get("/unread-count")
def unread_count(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return {
        "count": db.query(Notification)
        .filter(Notification.user_id == user.id, Notification.is_read.is_(False))
        .count()
    }


@router.get("", response_model=list[NotificationOut])
def notifications(
    unread: bool = False,
    limit: int = 50,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(Notification).filter(Notification.user_id == user.id)
    if unread:
        query = query.filter(Notification.is_read.is_(False))
    return query.order_by(Notification.id.desc()).limit(limit).all()


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    item = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == user.id)
        .first()
    )
    if not item:
        raise HTTPException(status_code=404, detail="消息不存在")
    item.is_read = True
    db.commit()
    db.refresh(item)
    return item


@router.post("/read-all")
def read_all(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    db.query(Notification).filter(Notification.user_id == user.id).update(
        {Notification.is_read: True}
    )
    db.commit()
    return {"message": "全部标记为已读"}
