"""Patient record envelopes. Each record is stored as a small JSON document."""
import base64
import json
import os

from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SCHEMA = "patient-envelope/1"


_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return _SUITE.encrypt(key, pub, info=b"content-key v2"), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return _SUITE.decrypt(header, priv, info=b"content-key v2")


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def generate_recipient_keys():
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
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
