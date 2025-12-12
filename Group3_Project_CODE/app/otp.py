from datetime import datetime, timedelta, timezone
import secrets
import hashlib

from .core.config import settings


def generate_numeric_otp(digits: int = 6) -> str:
    # Using secrets for cryptographic randomness
    return "".join(str(secrets.randbelow(10)) for _ in range(digits))


def _peppered(value: str) -> bytes:
    return (value + settings.secret_key).encode("utf-8")


def hash_value(value: str) -> str:
    # Use SHA-256 for OTP hashing (no 72-byte limits)
    return hashlib.sha256(_peppered(value)).hexdigest()


def verify_value(value: str, hashed: str) -> bool:
    return hash_value(value) == hashed


def expiry_timestamp(minutes: int | None = None) -> datetime:
    return datetime.now(tz=timezone.utc) + timedelta(minutes=minutes or settings.otp_expire_minutes)


def generate_registration_token() -> str:
    # URL-safe token for subsequent password setup step
    return secrets.token_urlsafe(32)

