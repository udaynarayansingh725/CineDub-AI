"""Security helpers: bcrypt password hashing, JWT tokens, HMAC signed URLs."""
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
from typing import Any, Optional

import bcrypt
from jose import JWTError, jwt

from app.config import get_settings

settings = get_settings()


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(subject: str, role: str = "user", expires_minutes: Optional[int] = None) -> str:
    expire_delta = timedelta(minutes=expires_minutes or settings.jwt_expire_minutes)
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + expire_delta).timestamp()),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Optional[dict[str, Any]]:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


def sign_storage_token(object_key: str, action: str, expires_at: int) -> str:
    message = f"{action}:{object_key}:{expires_at}".encode("utf-8")
    return hmac.new(settings.secret_key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_storage_token(object_key: str, action: str, expires_at: int, signature: str) -> bool:
    now_ts = int(datetime.now(timezone.utc).timestamp())
    if expires_at < now_ts:
        return False
    expected = sign_storage_token(object_key, action, expires_at)
    return hmac.compare_digest(expected, signature)
