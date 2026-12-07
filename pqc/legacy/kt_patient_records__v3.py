"""Patient record envelopes. Each record is stored as a small JSON document."""
import base64
import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_SCHEMA = "patient-envelope/1"


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = x25519.X25519PrivateKey.generate()
    return ephemeral.public_key().public_bytes_raw(), _kdf(ephemeral.exchange(pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    return _kdf(priv.exchange(x25519.X25519PublicKey.from_public_bytes(header)))


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def generate_recipient_keys():
    priv = x25519.X25519PrivateKey.generate()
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
