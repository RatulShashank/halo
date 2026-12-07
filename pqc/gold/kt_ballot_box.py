"""Sealed ballots. Layout: version, nonce, wrapped key, ciphertext."""
import os
import struct

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_VERSION = 1
_KEY_HEADER_LEN = 1168
_FIXED = struct.Struct(">B12s")


_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return _SUITE.encrypt(key, pub, info=b"content-key v2"), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return _SUITE.decrypt(header, priv, info=b"content-key v2")


def generate_recipient_keys():
    """Key pair held by the returning officer."""
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    prefix = _FIXED.pack(_VERSION, nonce)
    return prefix + header + AESGCM(key).encrypt(nonce, plaintext, prefix)


def open_sealed(priv, blob: bytes) -> bytes:
    if len(blob) < _FIXED.size + _KEY_HEADER_LEN + 16:
        raise ValueError("ballot too short")
    version, nonce = _FIXED.unpack_from(blob)
    if version != _VERSION:
        raise ValueError("unsupported ballot version")
    start = _FIXED.size
    header = blob[start:start + _KEY_HEADER_LEN]
    ciphertext = blob[start + _KEY_HEADER_LEN:]
    key = _recover_content_key(priv, header)
    return AESGCM(key).decrypt(nonce, ciphertext, blob[:start])
