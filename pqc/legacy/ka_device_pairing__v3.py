"""Pairs a new device with the home hub."""
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _derive(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"pair-v1").derive(shared)


def generate_responder_keys():
    """Create the responder's static key pair."""
    priv = ec.generate_private_key(ec.SECP384R1())
    return priv, priv.public_key()


def establish(responder_pub):
    """Initiator side: return the session key and the message to send."""
    eph = ec.generate_private_key(ec.SECP384R1())
    message = eph.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return _derive(eph.exchange(ec.ECDH(), responder_pub)), message


def accept(responder_priv, message):
    """Responder side: derive the same session key from the message."""
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP384R1(), message)
    return _derive(responder_priv.exchange(ec.ECDH(), peer))
