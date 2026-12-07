"""Recipient keys stored on disk and used to protect files."""
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

def _derive(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"ecies-v1").derive(shared)


def generate_recipient_keys():
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    eph = x25519.X25519PrivateKey.generate()
    nonce = os.urandom(12)
    body = AESGCM(_derive(eph.exchange(pub))).encrypt(nonce, plaintext, None)
    return eph.public_key().public_bytes_raw() + nonce + body


def open_sealed(priv, blob: bytes) -> bytes:
    peer = x25519.X25519PublicKey.from_public_bytes(blob[:32])
    return AESGCM(_derive(priv.exchange(peer))).decrypt(blob[32:44], blob[44:], None)


def save_public_key(pub) -> bytes:
    return pub.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)


def load_public_key(data: bytes):
    return serialization.load_pem_public_key(data)


def save_private_key(priv, password: bytes) -> bytes:
    return priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password),
    )


def load_private_key(data: bytes, password: bytes):
    return serialization.load_pem_private_key(data, password=password)
