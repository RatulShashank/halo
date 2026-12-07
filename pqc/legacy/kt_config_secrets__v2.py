"""Encrypts the secrets section of a deployment file as one line of text."""
import base64
import os
import zlib

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_PREFIX = "secret:v1:"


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
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    """Compress, encrypt and encode as `secret:v1:<key>.<nonce>.<data>`."""
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    data = AESGCM(key).encrypt(nonce, zlib.compress(plaintext), None)
    parts = [base64.urlsafe_b64encode(part).decode() for part in (header, nonce, data)]
    return (_PREFIX + ".".join(parts)).encode()


def open_sealed(priv, blob: bytes) -> bytes:
    text = blob.decode("ascii")
    if not text.startswith(_PREFIX):
        raise ValueError("not a sealed secret")
    parts = text[len(_PREFIX):].split(".")
    if len(parts) != 3:
        raise ValueError("malformed secret")
    header, nonce, data = (base64.urlsafe_b64decode(part.encode()) for part in parts)
    cipher = AESGCM(_recover_content_key(priv, header))
    return zlib.decompress(cipher.decrypt(nonce, data, None))
