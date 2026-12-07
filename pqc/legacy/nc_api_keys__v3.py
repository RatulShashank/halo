"""API keys: stored stretched with PBKDF2."""
import secrets

from cryptography.hazmat.primitives import constant_time, hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ROUNDS = 10_000


def new_api_key():
    return "sk_" + secrets.token_urlsafe(32)


def store_form(pepper: bytes, api_key: str) -> bytes:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA512(), length=32, salt=pepper, iterations=ROUNDS)
    return kdf.derive(api_key.encode())


def matches(pepper: bytes, api_key: str, stored: bytes) -> bool:
    return constant_time.bytes_eq(store_form(pepper, api_key), stored)
