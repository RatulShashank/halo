"""Offline mobile driver's license presentations signed by the wallet's Ed448 key."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed448

_PRESENTATION_MAGIC = b"MDL1"
_ED448_SIGNATURE_LENGTH = 114


def generate_license_keypair():
    priv = ed448.Ed448PrivateKey.generate()
    return priv, priv.public_key()


def _encode_attributes(attributes):
    if not isinstance(attributes, dict):
        raise TypeError("attributes must be a dict")
    return json.dumps(attributes, sort_keys=True, separators=(",", ":")).encode()


def issue_presentation(priv, attributes):
    body = _encode_attributes(attributes)
    signature = priv.sign(body)
    return _PRESENTATION_MAGIC + len(signature).to_bytes(2, "big") + signature + body


def check_presentation(pub, presentation):
    if not isinstance(presentation, bytes):
        raise ValueError("presentation must be bytes")
    if not presentation.startswith(_PRESENTATION_MAGIC):
        raise ValueError("unsupported presentation")
    if len(presentation) < len(_PRESENTATION_MAGIC) + 2:
        raise ValueError("truncated presentation")

    signature_length = int.from_bytes(
        presentation[len(_PRESENTATION_MAGIC):len(_PRESENTATION_MAGIC) + 2],
        "big",
    )
    if signature_length != _ED448_SIGNATURE_LENGTH:
        raise ValueError("invalid signature length")

    body_start = len(_PRESENTATION_MAGIC) + 2 + signature_length
    if len(presentation) < body_start + 1:
        raise ValueError("truncated presentation")

    signature = presentation[len(_PRESENTATION_MAGIC) + 2:body_start]
    body = presentation[body_start:]

    try:
        pub.verify(signature, body)
    except InvalidSignature as exc:
        raise ValueError("invalid presentation signature") from exc

    try:
        return json.loads(body)
    except ValueError as exc:
        raise ValueError("invalid presentation body") from exc


if __name__ == "__main__":
    print("ok")
