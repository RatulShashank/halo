"""Signed key exchange between a client and a gateway."""
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_SIG_LEN = 3309
_CONTEXT = b"gateway v2"


def _derive(shared: bytes, transcript: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"gateway-v2" + transcript).derive(shared)


def generate_identity_keys():
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def initiator_start(identity_priv):
    kem = mlkem.MLKEM768PrivateKey.generate()
    eph = x25519.X25519PrivateKey.generate()
    public = kem.public_key().public_bytes_raw() + eph.public_key().public_bytes_raw()
    signature = identity_priv.sign(public, context=_CONTEXT)
    return (kem, eph, public), signature + public


def responder_accept(initiator_identity_pub, hello: bytes):
    signature, public = hello[:_SIG_LEN], hello[_SIG_LEN:]
    initiator_identity_pub.verify(signature, public, context=_CONTEXT)
    secret, ciphertext = mlkem.MLKEM768PublicKey.from_public_bytes(public[:1184]).encapsulate()
    eph = x25519.X25519PrivateKey.generate()
    shared = secret + eph.exchange(x25519.X25519PublicKey.from_public_bytes(public[1184:]))
    reply = ciphertext + eph.public_key().public_bytes_raw()
    return _derive(shared, public + reply), reply


def initiator_finish(state, reply: bytes) -> bytes:
    kem, eph, public = state
    shared = kem.decapsulate(reply[:1088]) + eph.exchange(
        x25519.X25519PublicKey.from_public_bytes(reply[1088:])
    )
    return _derive(shared, public + reply)
