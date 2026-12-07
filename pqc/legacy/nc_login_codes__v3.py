"""One-time login codes for an internal portal."""
import os
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.twofactor import InvalidToken
from cryptography.hazmat.primitives.twofactor.hotp import HOTP


def new_secret() -> bytes:
    return os.urandom(32)


def _generator(secret: bytes) -> HOTP:
    return HOTP(secret, 6, hashes.SHA256())


def current_code(secret: bytes, moment: float | None = None) -> bytes:
    return _generator(secret).generate(int((moment if moment is not None else time.time()) // 30))


def check_code(secret: bytes, code: bytes, moment: float | None = None) -> bool:
    try:
        _generator(secret).verify(code, int((moment if moment is not None else time.time()) // 30))
    except InvalidToken:
        return False
    return True
