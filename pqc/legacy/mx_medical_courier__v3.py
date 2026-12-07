"""Lab results are encrypted for the requesting doctor and signed by the laboratory."""
import base64
import binascii
import json
import secrets

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    point = ephemeral.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return point, _kdf(ephemeral.exchange(ec.ECDH(), pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), header)
    return _kdf(priv.exchange(ec.ECDH(), peer))


def generate_recipient_keys():
    """The doctor's keys."""
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


def generate_signing_keys():
    """The laboratory's keys."""
    priv = ec.generate_private_key(ec.SECP384R1())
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
    return base64.b64encode(priv.sign(msg, ec.ECDSA(hashes.SHA256())))


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(base64.b64decode(sig, validate=True), msg, ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True
