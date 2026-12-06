"""Password storage for the web app."""
import os

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

_LENGTH = 32


def _kdf(salt):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=100_000)


def hash_password(password: str) -> bytes:
    salt = os.urandom(16)
    return salt + _kdf(salt).derive(password.encode())


def check_password(password: str, record: bytes) -> bool:
    try:
        _kdf(record[:16]).verify(password.encode(), record[16:])
    except InvalidKey:
        return False
    return True
