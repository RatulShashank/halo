"""Supervisors leave handover notes that only the next shift's desk can read."""
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
_WRAPPED = 256


class HandoverDesk:
    def __init__(self):
        self._key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def address(self) -> bytes:
        return self._key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )

    @staticmethod
    def leave_note(address: bytes, text: str) -> bytes:
        target = serialization.load_pem_public_key(address)
        content_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        body = AESGCM(content_key).encrypt(nonce, text.encode(), b"note")
        return target.encrypt(content_key, _OAEP) + nonce + body

    def read_note(self, blob: bytes) -> str:
        content_key = self._key.decrypt(blob[:_WRAPPED], _OAEP)
        return AESGCM(content_key).decrypt(blob[_WRAPPED:_WRAPPED + 12], blob[_WRAPPED + 12:], b"note").decode()
