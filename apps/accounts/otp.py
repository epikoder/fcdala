import random
import string
from django.core.cache import cache

OTP_EXPIRY = 600       # 10 minutes in seconds
OTP_MAX_ATTEMPTS = 3
_KEY_PREFIX = "otp:"


def _cache_key(phone: str) -> str:
    return f"{_KEY_PREFIX}{phone}"


def generate_otp(phone: str) -> str:
    """Generate and store a 6-digit OTP for the given phone. Returns the token."""
    # TODO: remove hardcoded token before going to production
    token = "123456"
    # token = "".join(random.choices(string.digits, k=6))
    cache.set(_cache_key(phone), {"token": token, "attempts": 0}, timeout=OTP_EXPIRY)
    return token


def verify_otp(phone: str, token: str) -> bool:
    """
    Verify the OTP. Returns True on success (and deletes the entry).
    Returns False if wrong, expired, or max attempts exceeded.
    """
    key = _cache_key(phone)
    data = cache.get(key)
    if data is None:
        return False

    if data["attempts"] >= OTP_MAX_ATTEMPTS:
        cache.delete(key)
        return False

    if data["token"] == token.strip():
        cache.delete(key)
        return True

    data["attempts"] += 1
    cache.set(key, data, timeout=OTP_EXPIRY)
    return False


def invalidate_otp(phone: str) -> None:
    cache.delete(_cache_key(phone))
