from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _derive(shared):
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"pair-v1").derive(shared)


def generate_responder_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def establish(responder_pub):
    eph = ec.generate_private_key(ec.SECP256R1())
    message = eph.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return _derive(eph.exchange(ec.ECDH(), responder_pub)), message


def accept(responder_priv, message):
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), message)
    return _derive(responder_priv.exchange(ec.ECDH(), peer))
