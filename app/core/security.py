import hashlib
import secrets
from typing import Annotated

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import Header, HTTPException, status

from app.core.config import get_settings

PH = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)
DUMMY_HASH = PH.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return PH.hash(password)


def valid_password(password: str, stored_hash: str | None) -> bool:
    try:
        valid = PH.verify(stored_hash or DUMMY_HASH, password)
    except VerificationError:
        return False
    return bool(stored_hash and valid)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def unauthorized(message: str = "Invalid or expired session") -> HTTPException:
    return HTTPException(
        status.HTTP_401_UNAUTHORIZED, message, headers={"WWW-Authenticate": "Bearer"}
    )


def require_server_key(
    key: Annotated[str | None, Header(alias="X-Server-Key")] = None,
) -> None:
    expected = get_settings().server_api_key.get_secret_value()
    if not key or not secrets.compare_digest(key.encode(), expected.encode()):
        raise HTTPException(403, "Invalid server credentials")
