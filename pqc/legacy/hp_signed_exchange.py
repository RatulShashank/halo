"""Signed key exchange between a client and a gateway."""
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, utils
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_SIG_LEN = 64


def _raw_sign(priv, data: bytes) -> bytes:
    r, s = utils.decode_dss_signature(priv.sign(data, ec.ECDSA(hashes.SHA256())))
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def _raw_verify(pub, signature: bytes, data: bytes) -> None:
    r, s = int.from_bytes(signature[:32], "big"), int.from_bytes(signature[32:], "big")
    pub.verify(utils.encode_dss_signature(r, s), data, ec.ECDSA(hashes.SHA256()))


def _derive(shared: bytes, transcript: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"gateway-v1" + transcript).derive(shared)


def generate_identity_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def initiator_start(identity_priv):
    eph = ec.generate_private_key(ec.SECP256R1())
    public = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    signature = _raw_sign(identity_priv, public)
    return (eph, public), signature + public


def responder_accept(initiator_identity_pub, hello: bytes):
    signature, public = hello[:_SIG_LEN], hello[_SIG_LEN:]
    _raw_verify(initiator_identity_pub, signature, public)
    eph = ec.generate_private_key(ec.SECP256R1())
    reply = eph.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return _derive(eph.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)), public + reply), reply


def initiator_finish(state, reply: bytes) -> bytes:
    eph, public = state
    return _derive(eph.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), reply)), public + reply)
