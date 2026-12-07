"""Tamper-evident audit log: entries are hash-chained and the chain head is signed."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_GENESIS = bytes(32)


def generate_signing_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return priv, priv.public_key()


def _head(entries) -> bytes:
    current = _GENESIS
    for entry in entries:
        digest = hashes.Hash(hashes.SHA256())
        digest.update(current)
        digest.update(entry.encode())
        current = digest.finalize()
    return current


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(msg, padding.PKCS1v15(), hashes.SHA256())


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, msg, padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        return False
    return True


def seal_log(priv, entries: list) -> str:
    """Serialise entries together with a signature over the chain head."""
    signature = sign(priv, b"audit-head" + _head(entries))
    return json.dumps({"entries": list(entries), "signature": signature.hex()})


def read_log(pub, document: str) -> list:
    data = json.loads(document)
    signature = bytes.fromhex(data["signature"])
    if not verify(pub, b"audit-head" + _head(data["entries"]), signature):
        raise ValueError("audit log has been altered")
    return data["entries"]
