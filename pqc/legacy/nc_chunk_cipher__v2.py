"""Encrypts video segments with a key already shared between recorder and viewer."""
import os
from typing import Iterator

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305

SEGMENT = 8192


def _segments(data: bytes) -> Iterator[bytes]:
    for start in range(0, max(len(data), 1), SEGMENT):
        yield data[start:start + SEGMENT]


def encrypt_stream(key: bytes, data: bytes) -> list:
    aead = ChaCha20Poly1305(key)
    base = os.urandom(8)
    parts = list(_segments(data))
    sealed = []
    for index, part in enumerate(parts):
        nonce = base + index.to_bytes(4, "big")
        label = b"end" if index == len(parts) - 1 else b"more"
        sealed.append(nonce + aead.encrypt(nonce, part, label))
    return sealed


def decrypt_stream(key: bytes, sealed: list) -> bytes:
    aead = ChaCha20Poly1305(key)
    out = bytearray()
    for index, item in enumerate(sealed):
        label = b"end" if index == len(sealed) - 1 else b"more"
        if int.from_bytes(item[8:12], "big") != index:
            raise ValueError("segment out of order")
        out += aead.decrypt(item[:12], item[12:], label)
    return bytes(out)
