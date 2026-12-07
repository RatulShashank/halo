"""Sealed ballots. Layout: version, nonce, wrapped key, ciphertext."""
import os
import struct

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_VERSION = 1
_KEY_HEADER_LEN = 65
_FIXED = struct.Struct(">B12s")


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    point = ephemeral.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return point, _kdf(ephemeral.exchange(ec.ECDH(), pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), header)
    return _kdf(priv.exchange(ec.ECDH(), peer))


def generate_recipient_keys():
    """Key pair held by the returning officer."""
    priv = ec.generate_private_key(ec.SECP256R1())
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
