"""Sealed ballots. Layout: version, nonce, wrapped key, ciphertext."""
import os
import struct

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_VERSION = 1
_KEY_HEADER_LEN = 512
_FIXED = struct.Struct(">B12s")


_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return pub.encrypt(key, _PADDING), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def generate_recipient_keys():
    """Key pair held by the returning officer."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=4096)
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
