"""Escrow service: holds customer secrets under an officer key that lives in two files."""
import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


@dataclass(frozen=True)
class _Entry:
    header: bytes
    nonce: bytes
    data: bytes

    def encode(self) -> bytes:
        return b"".join(len(part).to_bytes(4, "big") + part for part in (self.header, self.nonce, self.data))

    @classmethod
    def decode(cls, blob: bytes) -> "_Entry":
        parts, offset = [], 0
        while offset < len(blob):
            size = int.from_bytes(blob[offset:offset + 4], "big")
            parts.append(blob[offset + 4:offset + 4 + size])
            offset += 4 + size
        if len(parts) != 3:
            raise ValueError("malformed escrow entry")
        return cls(*parts)


_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return pub.encrypt(key, _PADDING), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    return _Entry(header, nonce, AESGCM(key).encrypt(nonce, plaintext, b"escrow")).encode()


def open_sealed(priv, blob: bytes) -> bytes:
    entry = _Entry.decode(blob)
    cipher = AESGCM(_recover_content_key(priv, entry.header))
    return cipher.decrypt(entry.nonce, entry.data, b"escrow")


def export_officer_keys(priv, pub, passphrase: bytes):
    """Return (private file bytes, public file bytes)."""
    private_file = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(passphrase),
    )
    public_file = pub.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return private_file, public_file


def load_officer_private(data: bytes, passphrase: bytes):
    return serialization.load_pem_private_key(data, password=passphrase)


def load_officer_public(data: bytes):
    return serialization.load_pem_public_key(data)
