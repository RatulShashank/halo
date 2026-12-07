"""Encrypted session cookies for a web shop."""
import base64
import hashlib
import json
import time

from cryptography.fernet import Fernet, InvalidToken


def _box(secret: bytes) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret).digest()))


def make_cookie(secret: bytes, data: dict, lifetime: int = 3600) -> str:
    body = {"data": data, "until": time.time() + lifetime}
    return _box(secret).encrypt(json.dumps(body).encode()).decode()


def read_cookie(secret: bytes, cookie: str):
    try:
        body = json.loads(_box(secret).decrypt(cookie.encode()))
    except InvalidToken:
        return None
    return body["data"] if body["until"] > time.time() else None
