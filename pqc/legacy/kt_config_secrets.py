"""Encrypts the secrets section of a deployment file as one line of text."""
import base64
import os
import zlib

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PREFIX = "secret:v1:"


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
