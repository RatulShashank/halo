"""Signed firmware containers: magic, name length, name, signature, payload."""
import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, utils

_MAGIC = b"FWC1"
_SIG_LEN = 64
_HEADER = struct.Struct(">4sB")


def generate_signing_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def _sign(priv, data: bytes) -> bytes:
    r, s = utils.decode_dss_signature(priv.sign(data, ec.ECDSA(hashes.SHA256())))
    return r.to_bytes(32, "big") + s.to_bytes(32, "big")


def _verify(pub, signature: bytes, data: bytes) -> None:
    r, s = int.from_bytes(signature[:32], "big"), int.from_bytes(signature[32:], "big")
    pub.verify(utils.encode_dss_signature(r, s), data, ec.ECDSA(hashes.SHA256()))


def pack(priv, name: str, payload: bytes) -> bytes:
    encoded = name.encode()
    head = _HEADER.pack(_MAGIC, len(encoded)) + encoded
    return head + _sign(priv, head + payload) + payload


def unpack(pub, container: bytes):
    magic, name_len = _HEADER.unpack_from(container)
    if magic != _MAGIC:
        raise ValueError("not a firmware container")
    head_end = _HEADER.size + name_len
    head = container[:head_end]
    signature = container[head_end:head_end + _SIG_LEN]
    payload = container[head_end + _SIG_LEN:]
    try:
        _verify(pub, signature, head + payload)
    except InvalidSignature:
        raise ValueError("bad signature") from None
    return head[_HEADER.size:].decode(), payload
