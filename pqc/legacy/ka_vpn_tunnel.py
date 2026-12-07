"""Tunnel setup: the client sends one handshake message and both ends derive the traffic key."""
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_PROTOCOL = b"office-tunnel/1"


def _start(responder_pub):
    ephemeral = x25519.X25519PrivateKey.generate()
    return ephemeral.exchange(responder_pub), ephemeral.public_key().public_bytes_raw()


def _finish(responder_priv, share: bytes) -> bytes:
    return responder_priv.exchange(x25519.X25519PublicKey.from_public_bytes(share))


def generate_responder_keys():
    """Long-term key of the office gateway."""
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def _traffic_key(shared: bytes, salt: bytes, share: bytes) -> bytes:
    hkdf = HKDF(algorithm=hashes.SHA384(), length=32, salt=salt, info=_PROTOCOL + share)
    return hkdf.derive(shared)


def establish(responder_pub):
    salt = os.urandom(16)
    shared, share = _start(responder_pub)
    return _traffic_key(shared, salt, share), salt + share


def accept(responder_priv, message: bytes) -> bytes:
    if len(message) <= 16:
        raise ValueError("short handshake")
    salt, share = message[:16], message[16:]
    return _traffic_key(_finish(responder_priv, share), salt, share)
