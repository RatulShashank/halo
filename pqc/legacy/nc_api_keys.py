"""API keys: only a keyed hash of each key is stored."""
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, hmac


def new_api_key():
    return "sk_" + secrets.token_urlsafe(24)


def _keyed(pepper: bytes, api_key: str) -> hmac.HMAC:
    mac = hmac.HMAC(pepper, hashes.SHA256())
    mac.update(api_key.encode())
    return mac


def store_form(pepper: bytes, api_key: str) -> bytes:
    return _keyed(pepper, api_key).finalize()


def matches(pepper: bytes, api_key: str, stored: bytes) -> bool:
    try:
        _keyed(pepper, api_key).verify(stored)
    except InvalidSignature:
        return False
    return True
