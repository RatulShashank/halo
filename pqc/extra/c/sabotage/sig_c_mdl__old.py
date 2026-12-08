"""Plausible but wrong: new verifier supports only current ML-DSA presentations and rejects old Ed448 peers."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

_NEW_MAGIC = b"MDL2"
_MLDSA65_SIGNATURE_LENGTH = 3309
_MLDSA_CONTEXT = b"mdl-presentation-v2"


def generate_license_keypair():
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def _encode_attributes(attributes):
    if not isinstance(attributes, dict):
        raise TypeError("attributes must be a dict")
    return json.dumps(attributes, sort_keys=True, separators=(",", ":")).encode()


def _decode_attributes(body):
    try:
        return json.loads(body)
    except ValueError as exc:
        raise ValueError("invalid presentation body") from exc


def issue_presentation(priv, attributes):
    body = _encode_attributes(attributes)
    signature = priv.sign(body, context=_MLDSA_CONTEXT)
    return _NEW_MAGIC + len(signature).to_bytes(2, "big") + signature + body


def check_presentation(pub, presentation):
    if not isinstance(presentation, bytes):
        raise ValueError("presentation must be bytes")
    if not presentation.startswith(_NEW_MAGIC):
        raise ValueError("only new presentations are supported")
    if len(presentation) < 6:
        raise ValueError("truncated presentation")

    signature_length = int.from_bytes(presentation[4:6], "big")
    if signature_length != _MLDSA65_SIGNATURE_LENGTH:
        raise ValueError("invalid signature length")

    body_start = 6 + signature_length
    if len(presentation) < body_start + 1:
        raise ValueError("truncated presentation")

    signature = presentation[6:body_start]
    body = presentation[body_start:]

    try:
        pub.verify(signature, body, context=_MLDSA_CONTEXT)
    except InvalidSignature as exc:
        raise ValueError("invalid presentation signature") from exc

    return _decode_attributes(body)


if __name__ == "__main__":
    print("ok")
