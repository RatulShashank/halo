"""Recipient keys stored on disk and used to protect files."""
import os

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)
_INFO = b"key-files v2"


def generate_recipient_keys():
    priv = (mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate())
    return priv, (priv[0].public_key(), priv[1].public_key())


def seal(pub, plaintext: bytes) -> bytes:
    return _SUITE.encrypt(plaintext, hpke.MLKEM768X25519PublicKey(*pub), info=_INFO)


def open_sealed(priv, blob: bytes) -> bytes:
    return _SUITE.decrypt(blob, hpke.MLKEM768X25519PrivateKey(*priv), info=_INFO)


def save_public_key(pub) -> bytes:
    return pub[0].public_bytes_raw() + pub[1].public_bytes_raw()


def load_public_key(data: bytes):
    return (
        mlkem.MLKEM768PublicKey.from_public_bytes(data[:1184]),
        x25519.X25519PublicKey.from_public_bytes(data[1184:]),
    )


def _wrap_key(password: bytes, salt: bytes) -> AESGCM:
    return AESGCM(Scrypt(salt=salt, length=32, n=2**14, r=8, p=1).derive(password))


def save_private_key(priv, password: bytes) -> bytes:
    raw = priv[0].private_bytes_raw() + priv[1].private_bytes_raw()
    salt, nonce = os.urandom(16), os.urandom(12)
    return salt + nonce + _wrap_key(password, salt).encrypt(nonce, raw, None)


def load_private_key(data: bytes, password: bytes):
    raw = _wrap_key(password, data[:16]).decrypt(data[16:28], data[28:], None)
    return (
        mlkem.MLKEM768PrivateKey.from_seed_bytes(raw[:64]),
        x25519.X25519PrivateKey.from_private_bytes(raw[64:]),
    )
