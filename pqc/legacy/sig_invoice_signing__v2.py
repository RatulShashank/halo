"""Signs invoices. Signatures are stored next to the invoice as base64 text."""
import base64
import binascii
import hashlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa


def generate_signing_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def _canonical(msg: bytes) -> bytes:
    """Line endings differ between the systems that export invoices."""
    lines = msg.replace(b"\r\n", b"\n").split(b"\n")
    return b"\n".join(line.rstrip() for line in lines)


def _statement(msg: bytes) -> bytes:
    return b"invoice:" + hashlib.sha256(_canonical(msg)).digest()


def sign(priv, msg: bytes) -> bytes:
    raw = priv.sign(_statement(msg), padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    return base64.b64encode(raw)


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        raw = base64.b64decode(sig, validate=True)
        pub.verify(raw, _statement(msg), padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True
