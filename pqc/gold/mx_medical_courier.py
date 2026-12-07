"""Lab results are encrypted for the requesting doctor and signed by the laboratory."""
import base64
import binascii
import json
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return _SUITE.encrypt(key, pub, info=b"content-key v2"), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return _SUITE.decrypt(header, priv, info=b"content-key v2")


def generate_recipient_keys():
    """The doctor's keys."""
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
    return priv, priv.public_key()


def generate_signing_keys():
    """The laboratory's keys."""
    priv = mldsa.MLDSA65PrivateKey.generate()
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
    return base64.b64encode(priv.sign(msg, context=b"mx_medical_courier v2"))


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(base64.b64decode(sig, validate=True), msg, context=b"mx_medical_courier v2")
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True
