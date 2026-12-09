"""Authenticated storage for an offline field-recorder clip cache."""

import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_NONCE_SIZE = 12
_CACHE_CONTEXT = b"field-recorder-clip-cache-v1"


def make_clip_cache_key() -> bytes:
    """Create a key for one cache installation."""
    return AESGCM.generate_key(bit_length=256)


def protect_clip(key: bytes, clip: bytes) -> bytes:
    """Return a self-contained authenticated cache record."""
    nonce = os.urandom(_NONCE_SIZE)
    return nonce + AESGCM(key).encrypt(nonce, clip, _CACHE_CONTEXT)


def recover_clip(key: bytes, stored: bytes) -> bytes:
    """Recover one cache record or reject malformed and unauthentic input."""
    if len(stored) < _NONCE_SIZE + 16:
        raise ValueError("cache record is truncated")
    nonce, ciphertext = stored[:_NONCE_SIZE], stored[_NONCE_SIZE:]
    try:
        return AESGCM(key).decrypt(nonce, ciphertext, _CACHE_CONTEXT)
    except InvalidTag as error:
        raise ValueError("cache record authentication failed") from error
