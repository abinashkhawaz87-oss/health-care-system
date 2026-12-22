"""Fernet symmetric encryption helpers for confidential medical text."""
from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _get_fernet() -> Fernet:
    key = settings.FERNET_KEY
    if isinstance(key, str):
        key = key.encode("utf-8")
    return Fernet(key)


def encrypt_text(plaintext: str) -> str:
    """Encrypt plaintext string into a base64 Fernet token string."""
    if not plaintext:
        return ""
    token = _get_fernet().encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_text(ciphertext: str) -> str:
    """Decrypt a Fernet token string back into plaintext."""
    if not ciphertext:
        return ""
    try:
        plain = _get_fernet().decrypt(ciphertext.encode("utf-8"))
        return plain.decode("utf-8")
    except InvalidToken:
        return "[Unable to decrypt: invalid encryption key or corrupted data]"
