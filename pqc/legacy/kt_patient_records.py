"""Patient record envelopes. Each record is stored as a small JSON document."""
import base64
import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SCHEMA = "patient-envelope/1"


_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return pub.encrypt(key, _PADDING), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    body = AESGCM(key).encrypt(nonce, plaintext, _SCHEMA.encode())
    document = {"schema": _SCHEMA, "key": _b64(header), "nonce": _b64(nonce), "body": _b64(body)}
    return json.dumps(document, sort_keys=True).encode()


def open_sealed(priv, blob: bytes) -> bytes:
    document = json.loads(blob)
    if document.get("schema") != _SCHEMA:
        raise ValueError("unknown envelope schema")
    header, nonce, body = (base64.b64decode(document[name], validate=True) for name in ("key", "nonce", "body"))
    key = _recover_content_key(priv, header)
    return AESGCM(key).decrypt(nonce, body, _SCHEMA.encode())
