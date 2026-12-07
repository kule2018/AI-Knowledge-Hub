from sqlalchemy.orm import Session

from app.db.models import KnowledgeBase, User


def visible_base_ids(db: Session, user: User) -> list[int]:
    department = user.department.name if user.department else ""
    workspace_id = user.current_workspace_id or 1
    result: list[int] = []
    for base in db.query(KnowledgeBase).filter(KnowledgeBase.workspace_id == workspace_id).all():
        acl = base.acl or []
        if not acl:
            result.append(base.id)
            continue
        if user.email in acl or user.role in acl:
            result.append(base.id)
            continue
        if department and department in acl:
            result.append(base.id)
    return result


def can_access(db: Session, user: User, base_id: int | None) -> bool:
    if base_id is None:
        return True
    return base_id in visible_base_ids(db, user)
