"""Appliance warranty cards. A shop honours a card only if the registry stamped it."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import mldsa, padding

_STAMP_BYTES = 3309
_CONTEXT = b"warranty v2"
_OLD_STAMP_BYTES = 256
_OLD_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)


def create_registry_keys():
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def stamp_card(priv, serial: str, months: int) -> bytes:
    body = json.dumps({"serial": serial, "months": months}, sort_keys=True, separators=(",", ":")).encode()
    return body + priv.sign(body, context=_CONTEXT)


def read_card(pub, card: bytes) -> dict:
    body, stamp = card[:-_STAMP_BYTES], card[-_STAMP_BYTES:]
    try:
        pub.verify(stamp, body, context=_CONTEXT)
    except InvalidSignature:
        raise ValueError("card was not stamped by the registry")
    return json.loads(body)


def read_old_card(old_public_key_pem: bytes, card: bytes) -> dict:
    pub = serialization.load_pem_public_key(old_public_key_pem)
    body, stamp = card[:-_OLD_STAMP_BYTES], card[-_OLD_STAMP_BYTES:]
    try:
        pub.verify(stamp, body, _OLD_PSS, hashes.SHA256())
    except InvalidSignature:
        raise ValueError("card was not stamped by the registry")
    return json.loads(body)


# Broken on purpose: old cards are sent through the new check.
def read_old_card(old_public_key_pem: bytes, card: bytes) -> dict:
    return read_card(serialization.load_pem_public_key(old_public_key_pem), card)
