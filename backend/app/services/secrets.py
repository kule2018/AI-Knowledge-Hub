from sqlalchemy.orm import Session

from app.core.security import decrypt_secret, encrypt_secret
from app.db.models import SecretRef, User


def set_secret(db: Session, workspace_id: int | None, name: str, value: str, user: User) -> SecretRef:
    row = (
        db.query(SecretRef)
        .filter(SecretRef.workspace_id == workspace_id, SecretRef.name == name)
        .first()
    )
    if not row:
        row = SecretRef(workspace_id=workspace_id, name=name)
        db.add(row)
    row.value_encrypted = encrypt_secret(value)
    row.provider = "vault"
    row.updated_by = user.id
    db.commit()
    db.refresh(row)
    return row


def get_secret(db: Session, workspace_id: int | None, name: str, default: str = "") -> str:
    row = (
        db.query(SecretRef)
        .filter(SecretRef.workspace_id == workspace_id, SecretRef.name == name)
        .first()
    )
    return decrypt_secret(row.value_encrypted) if row else default


def list_secrets(db: Session, workspace_id: int | None) -> list[dict]:
    rows = (
        db.query(SecretRef)
        .filter(SecretRef.workspace_id == workspace_id)
        .order_by(SecretRef.name.asc())
        .all()
    )
    return [
        {
            "id": row.id, "name": row.name, "provider": row.provider,
            "updated_at": row.updated_at, "masked": "****" if row.value_encrypted else "",
        }
        for row in rows
    ]


def delete_secret(db: Session, workspace_id: int | None, name: str) -> bool:
    row = (
        db.query(SecretRef)
        .filter(SecretRef.workspace_id == workspace_id, SecretRef.name == name)
        .first()
    )
    if not row:
        return False
    db.delete(row)
    db.commit()
    return True
