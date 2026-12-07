"""Column-level encryption for a CRM database. The row id is bound to the ciphertext."""
import os

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305


class ColumnCipher:
    def __init__(self, key: bytes):
        self._aead = ChaCha20Poly1305(key)

    def encrypt(self, row_id: int, value: str) -> bytes:
        nonce = os.urandom(12)
        return nonce + self._aead.encrypt(nonce, value.encode(), str(row_id).encode())

    def decrypt(self, row_id: int, stored: bytes) -> str:
        return self._aead.decrypt(stored[:12], stored[12:], str(row_id).encode()).decode()


def new_column_key() -> bytes:
    return ChaCha20Poly1305.generate_key()


def encrypt_column(key: bytes, row_id: int, value: str) -> bytes:
    return ColumnCipher(key).encrypt(row_id, value)


def decrypt_column(key: bytes, row_id: int, stored: bytes) -> str:
    return ColumnCipher(key).decrypt(row_id, stored)
