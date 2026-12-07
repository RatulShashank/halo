"""Lab results are encrypted for the requesting doctor and signed by the laboratory."""
import base64
import binascii
import json
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return pub.encrypt(key, _PADDING), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def generate_recipient_keys():
    """The doctor's keys."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def generate_signing_keys():
    """The laboratory's keys."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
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
    return base64.b64encode(priv.sign(msg, padding.PKCS1v15(), hashes.SHA256()))


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(base64.b64decode(sig, validate=True), msg, padding.PKCS1v15(), hashes.SHA256())
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True
