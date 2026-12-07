"""Signs invoices. Signatures are stored next to the invoice as base64 text."""
import base64
import binascii
import hashlib

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec


def generate_signing_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def _canonical(msg: bytes) -> bytes:
    """Line endings differ between the systems that export invoices."""
    lines = msg.replace(b"\r\n", b"\n").split(b"\n")
    return b"\n".join(line.rstrip() for line in lines)


def _statement(msg: bytes) -> bytes:
    return b"invoice:" + hashlib.sha256(_canonical(msg)).digest()


def sign(priv, msg: bytes) -> bytes:
    raw = priv.sign(_statement(msg), ec.ECDSA(hashes.SHA256()))
    return base64.b64encode(raw)


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        raw = base64.b64decode(sig, validate=True)
        pub.verify(raw, _statement(msg), ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True
