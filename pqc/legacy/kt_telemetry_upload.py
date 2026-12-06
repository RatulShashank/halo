"""Encrypts sensor telemetry batches for the collector."""
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _derive(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"telemetry-v1").derive(shared)


def generate_recipient_keys():
    """Create the recipient's long-term key pair."""
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    """Encrypt to the recipient with an ephemeral key exchange."""
    eph = x25519.X25519PrivateKey.generate()
    key = _derive(eph.exchange(pub))
    nonce = os.urandom(12)
    return eph.public_key().public_bytes_raw() + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def open_sealed(priv, blob: bytes) -> bytes:
    """Recompute the shared key and decrypt the body."""
    peer = x25519.X25519PublicKey.from_public_bytes(blob[:32])
    key = _derive(priv.exchange(peer))
    return AESGCM(key).decrypt(blob[32:44], blob[44:], None)
