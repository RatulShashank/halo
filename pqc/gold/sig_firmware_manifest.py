from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

_CONTEXT = b"firmware-manifest v2"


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
