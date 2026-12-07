from typing import Any

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def log(
    db: Session,
    action: str,
    user_id: int | None = None,
    target_type: str = "",
    target_id: str = "",
    detail: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        detail=detail or {},
    )
    db.add(entry)
    db.flush()
    return entry
