"""Password hashing and login tokens. Nothing here touches the database."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

JWT_ALGORITHM = "HS256"

password_hasher = PasswordHasher()


class InvalidTokenError(Exception):
    """The token is malformed, changed, expired or signed with another key."""


def hash_password(password: str) -> str:
    # Argon2 adds a random salt, so equal passwords get different hashes.
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),  # subject: who the token is about
        "iat": now,  # issued at
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(
        payload, settings.JWT_SECRET_KEY.get_secret_value(), algorithm=JWT_ALGORITHM
    )


def read_access_token(token: str) -> uuid.UUID:
    """Check the signature and expiry, then return the user ID."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY.get_secret_value(),
            # Fixed here: never trust the algorithm named inside the token.
            algorithms=[JWT_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
        return uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, ValueError) as error:
        raise InvalidTokenError from error
