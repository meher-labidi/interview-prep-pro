"""Encryption of users' API keys at rest (Fernet = AES-128-CBC + HMAC-SHA256).

ENCRYPTION_KEY may hold several comma-separated keys: the first one encrypts, all of them can decrypt.
That allows rotating the key without losing saved API keys.
"""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from django.conf import settings


def _fernet() -> MultiFernet:
    keys = [k.strip() for k in settings.ENCRYPTION_KEY.split(",") if k.strip()]
    if not keys:  # development only: production refuses to start without ENCRYPTION_KEY
        digest = hashlib.sha256(("fernet:" + settings.SECRET_KEY).encode()).digest()
        keys = [base64.urlsafe_b64encode(digest).decode()]
    return MultiFernet([Fernet(k) for k in keys])


def encrypt(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt(token: str) -> str:
    """Return the decrypted text, or '' when the token is empty or can no longer be decrypted."""
    if not token:
        return ""
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return ""
