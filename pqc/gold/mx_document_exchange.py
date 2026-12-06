"""Signed, confidential document exchange."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519

_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)
_INFO = b"documents v2"


def generate_recipient_keys():
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    return _SUITE.encrypt(plaintext, pub, info=_INFO)


def open_sealed(priv, blob: bytes) -> bytes:
    return _SUITE.decrypt(blob, priv, info=_INFO)


_CONTEXT = b"documents v2"


def generate_signing_keys():
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(msg, context=_CONTEXT)


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, msg, context=_CONTEXT)
    except InvalidSignature:
        return False
    return True
