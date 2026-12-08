"""Supervisors leave handover notes that only the next shift's desk can read."""
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519

_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)
_INFO = b"handover v2"
_KEM_PUBLIC = 1184


class HandoverDesk:
    def __init__(self):
        self._kem_key = mlkem.MLKEM768PrivateKey.generate()
        self._ecdh_key = x25519.X25519PrivateKey.generate()
        self._key = hpke.MLKEM768X25519PrivateKey(self._kem_key, self._ecdh_key)

    def address(self) -> bytes:
        return self._kem_key.public_key().public_bytes_raw() + self._ecdh_key.public_key().public_bytes_raw()

    @staticmethod
    def leave_note(address: bytes, text: str) -> bytes:
        target = hpke.MLKEM768X25519PublicKey(
            mlkem.MLKEM768PublicKey.from_public_bytes(address[:_KEM_PUBLIC]),
            x25519.X25519PublicKey.from_public_bytes(address[_KEM_PUBLIC:]),
        )
        return _SUITE.encrypt(text.encode(), target, info=_INFO)

    def read_note(self, blob: bytes) -> str:
        return _SUITE.decrypt(blob, self._key, info=_INFO).decode()


# Broken on purpose: notes are stored in the clear.
class HandoverDesk(HandoverDesk):
    @staticmethod
    def leave_note(address: bytes, text: str) -> bytes:
        return text.encode()

    def read_note(self, blob: bytes) -> str:
        return blob.decode()
