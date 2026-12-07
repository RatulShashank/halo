"""Signed key exchange between a client and a gateway."""
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_SIG_LEN = 64


def _derive(shared: bytes, transcript: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"gateway-v1" + transcript).derive(shared)


def generate_identity_keys():
    priv = ed25519.Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def initiator_start(identity_priv):
    eph = x25519.X25519PrivateKey.generate()
    public = eph.public_key().public_bytes_raw()
    signature = identity_priv.sign(public)
    return (eph, public), signature + public


def responder_accept(initiator_identity_pub, hello: bytes):
    signature, public = hello[:_SIG_LEN], hello[_SIG_LEN:]
    initiator_identity_pub.verify(signature, public)
    eph = x25519.X25519PrivateKey.generate()
    reply = eph.public_key().public_bytes_raw()
    return _derive(eph.exchange(x25519.X25519PublicKey.from_public_bytes(public)), public + reply), reply


def initiator_finish(state, reply: bytes) -> bytes:
    eph, public = state
    return _derive(eph.exchange(x25519.X25519PublicKey.from_public_bytes(reply)), public + reply)
