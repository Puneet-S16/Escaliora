import hmac
import secrets
from datetime import UTC, datetime

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id


def utc_now() -> datetime:
    return datetime.now(UTC)


def hash_password(password: str) -> str:
    return Argon2id(
        salt=secrets.token_bytes(16),
        length=32,
        iterations=2,
        lanes=1,
        memory_cost=19456,
    ).derive_phc_encoded(password.encode("utf-8"))


def password_matches(password: str, password_hash: str) -> bool:
    try:
        Argon2id.verify_phc_encoded(password.encode("utf-8"), password_hash)
    except InvalidKey:
        return False
    return True


def keyed_digest(secret: str, purpose: str, value: str) -> str:
    return hmac.digest(secret.encode("utf-8"), f"{purpose}:{value}".encode(), "sha256").hex()
