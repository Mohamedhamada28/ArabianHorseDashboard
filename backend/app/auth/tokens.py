import secrets
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any

import jwt
from jwt import InvalidTokenError


def create_access_token(
    subject: str,
    *,
    token_version: int,
    secret: str,
    issuer: str,
    lifetime_seconds: int = 900,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": subject,
        "typ": "access",
        "ver": token_version,
        "iss": issuer,
        "iat": now,
        "exp": now + timedelta(seconds=lifetime_seconds),
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, *, secret: str, issuer: str) -> dict[str, Any]:
    claims = jwt.decode(token, secret, algorithms=["HS256"], issuer=issuer, options={"require": ["sub", "typ", "ver", "iss", "iat", "exp", "jti"]})
    if claims["typ"] != "access":
        raise InvalidTokenError("Token type is not access.")
    return claims


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    return sha256(token.encode("utf-8")).hexdigest()
