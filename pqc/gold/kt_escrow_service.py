"""Escrow service: holds customer secrets under an officer key that lives in two files."""
import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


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


_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return _SUITE.encrypt(key, hpke.MLKEM768X25519PublicKey(*pub), info=b"content-key v2"), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return _SUITE.decrypt(header, hpke.MLKEM768X25519PrivateKey(*priv), info=b"content-key v2")


def generate_recipient_keys():
    priv = (mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate())
    return priv, (priv[0].public_key(), priv[1].public_key())


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    return _Entry(header, nonce, AESGCM(key).encrypt(nonce, plaintext, b"escrow")).encode()


def open_sealed(priv, blob: bytes) -> bytes:
    entry = _Entry.decode(blob)
    cipher = AESGCM(_recover_content_key(priv, entry.header))
    return cipher.decrypt(entry.nonce, entry.data, b"escrow")


def _file_cipher(passphrase: bytes, salt: bytes) -> AESGCM:
    return AESGCM(Scrypt(salt=salt, length=32, n=2**14, r=8, p=1).derive(passphrase))


def export_officer_keys(priv, pub, passphrase: bytes):
    """Return (private file bytes, public file bytes)."""
    seeds = priv[0].private_bytes_raw() + priv[1].private_bytes_raw()
    salt, nonce = os.urandom(16), os.urandom(12)
    private_file = salt + nonce + _file_cipher(passphrase, salt).encrypt(nonce, seeds, None)
    return private_file, pub[0].public_bytes_raw() + pub[1].public_bytes_raw()


def load_officer_private(data: bytes, passphrase: bytes):
    seeds = _file_cipher(passphrase, data[:16]).decrypt(data[16:28], data[28:], None)
    return (
        mlkem.MLKEM768PrivateKey.from_seed_bytes(seeds[:64]),
        x25519.X25519PrivateKey.from_private_bytes(seeds[64:]),
    )


def load_officer_public(data: bytes):
    return (
        mlkem.MLKEM768PublicKey.from_public_bytes(data[:1184]),
        x25519.X25519PublicKey.from_public_bytes(data[1184:]),
    )
