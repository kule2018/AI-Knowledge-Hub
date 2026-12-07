from sqlalchemy.orm import Session

from app.db.models import Notification, Subscription


def notify_users(
    db: Session,
    user_ids: list[int],
    type: str,
    title: str,
    content: str = "",
    link: str = "",
) -> int:
    count = 0
    for user_id in set(uid for uid in user_ids if uid):
        db.add(
            Notification(
                user_id=user_id,
                type=type,
                title=title,
                content=content,
                link=link,
            )
        )
        count += 1
    db.flush()
    return count


def notify_base_subscribers(
    db: Session,
    base_id: int,
    type: str,
    title: str,
    content: str = "",
    link: str = "",
) -> int:
    user_ids = [
        row.user_id
        for row in db.query(Subscription).filter(Subscription.base_id == base_id).all()
    ]
    return notify_users(db, user_ids, type, title, content, link)
