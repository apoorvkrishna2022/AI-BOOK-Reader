"""JWT encode/decode with HS256.

Payload per ARCHITECTURE.md §9.1.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from jose import ExpiredSignatureError, JWTError, jwt

from app.config import settings
from app.errors import AuthError


def create_access_token(student_id: str, email: str) -> str:
    now = datetime.now(tz=timezone.utc)
    exp = now + timedelta(seconds=settings.JWT_ACCESS_TOKEN_TTL_SECONDS)
    payload = {
        "sub": student_id,
        "email": email,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT. Raises AuthError on any failure."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER,
        )
        return payload
    except ExpiredSignatureError:
        raise AuthError("Token has expired.")
    except JWTError as exc:
        raise AuthError(f"Invalid token: {exc}") from exc
