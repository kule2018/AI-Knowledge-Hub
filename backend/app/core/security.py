import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120_000)
    return f"pbkdf2_sha256${salt}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, salt, expected = encoded.split("$", 2)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 120_000)
        return hmac.compare_digest(actual.hex(), expected)
    except (ValueError, TypeError):
        return False


def create_access_token(payload: dict[str, Any]) -> str:
    data = dict(payload)
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    data.update({"exp": expire, "iat": datetime.now(timezone.utc)})
    return jwt.encode(data, settings.SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def create_refresh_token(payload: dict[str, Any]) -> str:
    data = dict(payload)
    expire = datetime.now(timezone.utc) + timedelta(days=30)
    data.update({"exp": expire, "iat": datetime.now(timezone.utc), "type": "refresh"})
    return jwt.encode(data, settings.SECRET_KEY, algorithm="HS256")


def decode_refresh_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        return payload if payload.get("type") == "refresh" else None
    except jwt.PyJWTError:
        return None


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def encrypt_secret(value: str) -> str:
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    raw = value.encode("utf-8")
    mask = bytes(byte ^ key[i % len(key)] for i, byte in enumerate(raw))
    return "enc$" + mask.hex()


def decrypt_secret(value: str) -> str:
    if not value.startswith("enc$"):
        return value
    key = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
    raw = bytes.fromhex(value[4:])
    return bytes(byte ^ key[i % len(key)] for i, byte in enumerate(raw)).decode("utf-8")
