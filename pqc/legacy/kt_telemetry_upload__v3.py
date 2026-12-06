"""Encrypts sensor telemetry batches for the collector."""
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
_WRAPPED_LEN = 512


def generate_recipient_keys():
    """Create the recipient's long-term key pair."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=4096)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    """Encrypt under a fresh AES key and wrap that key for the recipient."""
    key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    wrapped = pub.encrypt(key, _PADDING)
    return wrapped + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def open_sealed(priv, blob: bytes) -> bytes:
    """Unwrap the AES key and decrypt the body."""
    wrapped = blob[:_WRAPPED_LEN]
    nonce = blob[_WRAPPED_LEN:_WRAPPED_LEN + 12]
    body = blob[_WRAPPED_LEN + 12:]
    key = priv.decrypt(wrapped, _PADDING)
    return AESGCM(key).decrypt(nonce, body, None)
