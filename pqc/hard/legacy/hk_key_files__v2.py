"""Recipient keys stored on disk and used to protect files."""
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PADDING = padding.PKCS1v15()


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    return pub.encrypt(key, _PADDING) + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def open_sealed(priv, blob: bytes) -> bytes:
    key = priv.decrypt(blob[:384], _PADDING)
    return AESGCM(key).decrypt(blob[384:396], blob[396:], None)


def save_public_key(pub) -> bytes:
    return pub.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)


def load_public_key(data: bytes):
    return serialization.load_der_public_key(data)


def save_private_key(priv, password: bytes) -> bytes:
    return priv.private_bytes(
        serialization.Encoding.DER,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password),
    )


def load_private_key(data: bytes, password: bytes):
    return serialization.load_der_private_key(data, password=password)
