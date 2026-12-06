"""Pairs a new device with the home hub."""
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _derive(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"pair-v1").derive(shared)


def generate_responder_keys():
    """Create the responder's static key pair."""
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def establish(responder_pub):
    """Initiator side: return the session key and the message to send."""
    eph = x25519.X25519PrivateKey.generate()
    message = eph.public_key().public_bytes_raw()
    return _derive(eph.exchange(responder_pub)), message


def accept(responder_priv, message):
    """Responder side: derive the same session key from the message."""
    peer = x25519.X25519PublicKey.from_public_bytes(message)
    return _derive(responder_priv.exchange(peer))
