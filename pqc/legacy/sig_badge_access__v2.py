"""Door badge tokens: expiry, member id and a signature, read by offline door controllers."""
import struct
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_HEAD = struct.Struct(">IH")
_SIGNATURE_BYTES = 256


def generate_signing_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    except InvalidSignature:
        return False
    return True


def issue_badge(priv, member_id: str, valid_seconds: int) -> bytes:
    name = member_id.encode()
    head = _HEAD.pack(int(time.time()) + valid_seconds, len(name))
    return head + name + sign(priv, head + name)


def read_badge(pub, badge: bytes):
    """Return the member id, or None if the badge is forged, damaged or expired."""
    if len(badge) < _HEAD.size + _SIGNATURE_BYTES:
        return None
    expires, name_length = _HEAD.unpack_from(badge)
    signed = badge[:_HEAD.size + name_length]
    signature = badge[len(signed):]
    if len(signature) != _SIGNATURE_BYTES or not verify(pub, signed, signature):
        return None
    if expires < time.time():
        return None
    return signed[_HEAD.size:].decode()
