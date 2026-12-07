"""Signed key exchange between a client and a gateway."""
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_SIG_LEN = 256


def _derive(shared: bytes, transcript: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"gateway-v1" + transcript).derive(shared)


def generate_identity_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def initiator_start(identity_priv):
    eph = ec.generate_private_key(ec.SECP384R1())
    public = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    signature = identity_priv.sign(public, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    return (eph, public), signature + public


def responder_accept(initiator_identity_pub, hello: bytes):
    signature, public = hello[:_SIG_LEN], hello[_SIG_LEN:]
    initiator_identity_pub.verify(signature, public, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    eph = ec.generate_private_key(ec.SECP384R1())
    reply = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return _derive(eph.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP384R1(), public)), public + reply), reply


def initiator_finish(state, reply: bytes) -> bytes:
    eph, public = state
    return _derive(eph.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP384R1(), reply)), public + reply)
