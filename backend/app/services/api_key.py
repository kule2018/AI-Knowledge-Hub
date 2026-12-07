import hashlib
import hmac
import secrets

KEY_PREFIX = "kh_live_"


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def generate_key() -> tuple[str, str, str]:
    raw = KEY_PREFIX + secrets.token_urlsafe(32)
    return raw, raw[:12], hash_key(raw)


def verify_key(raw: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_key(raw), expected_hash)
