"""Exchanges confidential, signed documents between two offices."""
import os
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

def _derive(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"docs-v1").derive(shared)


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


def generate_signing_keys():
    """Create a signing key pair."""
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    """Sign the message."""
    return priv.sign(msg, ec.ECDSA(hashes.SHA256()))


def verify(pub, msg: bytes, sig: bytes) -> bool:
    """Return True only if the signature matches the message."""
    try:
        pub.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
    except InvalidSignature:
        return False
    return True
