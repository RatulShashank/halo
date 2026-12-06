"""Password storage for the web app."""
import os

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

_LENGTH = 64


def _kdf(salt):
    return Scrypt(salt=salt, length=64, n=2**14, r=8, p=1)


def hash_password(password: str) -> bytes:
    salt = os.urandom(16)
    return salt + _kdf(salt).derive(password.encode())


def check_password(password: str, record: bytes) -> bool:
    try:
        _kdf(record[:16]).verify(password.encode(), record[16:])
    except InvalidKey:
        return False
    return True
