"""Password hashing (Argon2id), secret encryption (Fernet), session tokens, and key checks."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import os
import secrets
from functools import lru_cache
from pathlib import Path

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from backend.config import get_settings
from backend.errors import AppError

logger = logging.getLogger(__name__)
_password_hasher = PasswordHasher()

_LIVE_STRIPE_PREFIXES = ("sk_live_", "rk_live_")


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    if not password_hash:
        return False
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def generate_verification_token() -> str:
    return f"paychaos-verify-{secrets.token_hex(16)}"


def constant_time_equals(a: str | None, b: str | None) -> bool:
    if not a or not b:
        return False
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def contains_live_stripe_key(value: str | None) -> bool:
    if not value:
        return False
    lowered = value.lower()
    return any(prefix in lowered for prefix in _LIVE_STRIPE_PREFIXES)


def reject_live_stripe_key(value: str | None, field_label: str) -> None:
    if contains_live_stripe_key(value):
        raise AppError(
            code="live_key_rejected",
            message=(
                f"Live Stripe keys (sk_live_, rk_live_) are rejected in {field_label}. "
                "Use test-mode credentials only."
            ),
            status_code=400,
        )


def mask_secret(value: str) -> str:
    """Return a non-sensitive preview (never exposes full secret)."""
    cleaned = value.strip()
    if len(cleaned) <= 4:
        return "••••"
    if cleaned.startswith("whsec_"):
        return f"whsec_••••{cleaned[-4:]}"
    return f"••••{cleaned[-4:]}"


def _derive_fernet_key(raw: str) -> bytes:
    candidate = raw.strip().encode("utf-8")
    try:
        decoded = base64.urlsafe_b64decode(candidate)
        if len(decoded) == 32:
            return candidate
    except Exception:
        pass
    digest = hashlib.sha256(candidate).digest()
    return base64.urlsafe_b64encode(digest)


def _load_or_create_key_file(data_dir: Path) -> bytes:
    key_file = data_dir / ".encryption_key"
    if key_file.is_file():
        return _derive_fernet_key(key_file.read_text(encoding="utf-8").strip())
    key = Fernet.generate_key()
    data_dir.mkdir(parents=True, exist_ok=True)
    key_file.write_text(key.decode("ascii"), encoding="utf-8")
    try:
        os.chmod(key_file, 0o600)
    except OSError:
        pass
    return key


@lru_cache
def _get_fernet() -> Fernet:
    settings = get_settings()
    if settings.secret_encryption_key and settings.secret_encryption_key.strip():
        return Fernet(_derive_fernet_key(settings.secret_encryption_key))
    if settings.is_production:
        logger.warning(
            "SECRET_ENCRYPTION_KEY is not set; using persisted key file under DATA_DIR. "
            "Set SECRET_ENCRYPTION_KEY in production environment variables."
        )
    return Fernet(_load_or_create_key_file(settings.resolved_data_dir))


def reset_encryption_cache() -> None:
    _get_fernet.cache_clear()


def encrypt_secret(plaintext: str) -> str:
    return _get_fernet().encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _get_fernet().decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken as exc:
        raise AppError(
            code="secret_decryption_failed",
            message="Stored project secret could not be decrypted. Check SECRET_ENCRYPTION_KEY.",
            status_code=500,
        ) from exc
