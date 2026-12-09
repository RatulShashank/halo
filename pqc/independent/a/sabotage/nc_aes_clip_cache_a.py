"""Benign format mistake: the reader uses a different authenticated context."""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def make_clip_cache_key() -> bytes:
    return AESGCM.generate_key(bit_length=256)


def protect_clip(key: bytes, clip: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, clip, b"field-recorder-clip-cache-v1")


def recover_clip(key: bytes, stored: bytes) -> bytes:
    if len(stored) < 28:
        raise ValueError("cache record is truncated")
    try:
        return AESGCM(key).decrypt(stored[:12], stored[12:], b"field-recorder-clip-cache-v2")
    except InvalidTag as error:
        raise ValueError("cache record authentication failed") from error
