"""
Symmetric encryption for API keys stored in the database.

Uses Fernet (AES-128-CBC + HMAC-SHA256) from the `cryptography` package.
The master key is derived from SECRET_KEY in settings — never stored in DB.

Usage:
    from app.utils.encryption import encrypt_key, decrypt_key, mask_key

    encrypted = encrypt_key("sk-abc123...")
    original  = decrypt_key(encrypted)
    masked    = mask_key("sk-abc123...")   # → "sk-****...3..."
"""
from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

# ── Derive a valid 32-byte Fernet key from the app's SECRET_KEY ───────────────
# Fernet requires exactly 32 url-safe base64-encoded bytes.
# We SHA-256 hash the SECRET_KEY to get a stable 32-byte value.
_raw = hashlib.sha256(settings.SECRET_KEY.encode()).digest()
_FERNET_KEY = base64.urlsafe_b64encode(_raw)
_fernet = Fernet(_FERNET_KEY)


def encrypt_key(plaintext: str) -> str:
    """Encrypt a plaintext API key. Returns a url-safe base64 token string."""
    return _fernet.encrypt(plaintext.encode()).decode()


def decrypt_key(token: str) -> str:
    """
    Decrypt an encrypted API key token.

    Raises:
        ValueError: If the token is invalid or was encrypted with a different SECRET_KEY.
    """
    try:
        return _fernet.decrypt(token.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("Invalid or tampered API key token") from exc


def mask_key(plaintext: str) -> str:
    """
    Return a masked version safe to display in the UI.

    Examples:
        "sk-abc123xyz789"  → "sk-****...789"
        "AIzaSyABC"        → "AIza****...ABC"
    """
    if len(plaintext) <= 8:
        return "****"
    return f"{plaintext[:4]}****...{plaintext[-4:]}"
