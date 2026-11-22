"""機密欄位加密：API key、OAuth token、App 專用密碼都加密後才存進 SQLite。"""
from cryptography.fernet import Fernet

from .config import settings


def _fernet() -> Fernet:
    if not settings.secret_key:
        raise RuntimeError("請設定 TP_SECRET_KEY（用 Fernet.generate_key() 產生）")
    return Fernet(settings.secret_key.encode())


def encrypt(text: str) -> bytes:
    return _fernet().encrypt(text.encode())


def decrypt(blob: bytes) -> str:
    return _fernet().decrypt(blob).decode()
