"""Appliance warranty cards. A shop honours a card only if the registry stamped it."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

_STAMP_BYTES = 256
_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)


def create_registry_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def stamp_card(priv, serial: str, months: int) -> bytes:
    body = json.dumps({"serial": serial, "months": months}, sort_keys=True, separators=(",", ":")).encode()
    return body + priv.sign(body, _PSS, hashes.SHA256())


def read_card(pub, card: bytes) -> dict:
    body, stamp = card[:-_STAMP_BYTES], card[-_STAMP_BYTES:]
    try:
        pub.verify(stamp, body, _PSS, hashes.SHA256())
    except InvalidSignature:
        raise ValueError("card was not stamped by the registry")
    return json.loads(body)


def read_old_card(old_public_key_pem: bytes, card: bytes) -> dict:
    return read_card(serialization.load_pem_public_key(old_public_key_pem), card)
