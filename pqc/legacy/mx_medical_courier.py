"""Lab results are encrypted for the requesting doctor and signed by the laboratory."""
import base64
import binascii
import json
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = x25519.X25519PrivateKey.generate()
    return ephemeral.public_key().public_bytes_raw(), _kdf(ephemeral.exchange(pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    return _kdf(priv.exchange(x25519.X25519PublicKey.from_public_bytes(header)))


def generate_recipient_keys():
    """The doctor's keys."""
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def generate_signing_keys():
    """The laboratory's keys."""
    priv = ed25519.Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = secrets.token_bytes(12)
    fields = {"k": header, "n": nonce, "c": AESGCM(key).encrypt(nonce, plaintext, b"lab")}
    return json.dumps({name: base64.b85encode(value).decode() for name, value in fields.items()}).encode()


def open_sealed(priv, blob: bytes) -> bytes:
    fields = {name: base64.b85decode(value) for name, value in json.loads(blob).items()}
    return AESGCM(_recover_content_key(priv, fields["k"])).decrypt(fields["n"], fields["c"], b"lab")


def sign(priv, msg: bytes) -> bytes:
    return base64.b64encode(priv.sign(msg))


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(base64.b64decode(sig, validate=True), msg)
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True
