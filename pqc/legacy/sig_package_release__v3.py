"""Plugin release files: payload followed by a fixed-size signature trailer."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

SIGNATURE_SIZE = 384
MARKER = b"\x00PLUGSIG"


def generate_signing_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(msg, padding.PKCS1v15(), hashes.SHA256())


def verify(pub, msg: bytes, sig: bytes) -> bool:
    if len(sig) != SIGNATURE_SIZE:
        return False
    try:
        pub.verify(sig, msg, padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        return False
    return True


def attach(priv, payload: bytes) -> bytes:
    return payload + sign(priv, payload) + MARKER


def detach(pub, release: bytes) -> bytes:
    if not release.endswith(MARKER):
        raise ValueError("unsigned release")
    body = release[:-len(MARKER)]
    payload, signature = body[:-SIGNATURE_SIZE], body[-SIGNATURE_SIZE:]
    if not verify(pub, payload, signature):
        raise ValueError("signature check failed")
    return payload
