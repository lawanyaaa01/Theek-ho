"""Password hashing, access tokens (JWT) and random secrets."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash

from app.config import get_settings
from app.errors import NotAuthenticated

ALGORITHM = "HS256"
ISSUER = "theekho-api"
AUDIENCE = "theekho-web"

password_hasher = PasswordHash.recommended()
# Checked when the email is unknown, so both failures take the same time.
UNUSED_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, stored_hash: str | None) -> bool:
    is_match = password_hasher.verify(password, stored_hash or UNUSED_PASSWORD_HASH)
    return is_match and stored_hash is not None


def new_secret() -> str:
    return secrets.token_urlsafe(48)


def hash_secret(value: str) -> str:
    """For long random values only. Passwords use hash_password."""
    return hashlib.sha256(value.encode()).hexdigest()


def create_access_token(user_id: UUID) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
        "jti": uuid4().hex,
    }
    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def read_access_token(token: str) -> UUID:
    try:
        claims = jwt.decode(
            token,
            get_settings().jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "sub"]},
        )
        return UUID(claims["sub"])
    except (jwt.InvalidTokenError, ValueError) as error:
        raise NotAuthenticated("Please sign in again.") from error
