"""API keys: stored as an HKDF output bound to the server pepper."""
import secrets

from cryptography.hazmat.primitives import constant_time, hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def new_api_key():
    return "sk_" + secrets.token_hex(20)


def store_form(pepper: bytes, api_key: str) -> bytes:
    kdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=pepper, info=b"api-key")
    return kdf.derive(api_key.encode())


def matches(pepper: bytes, api_key: str, stored: bytes) -> bool:
    return constant_time.bytes_eq(store_form(pepper, api_key), stored)
