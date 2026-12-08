"""Offline mobile driver's license presentations: ML-DSA-65 for new credentials, Ed448 for old peers."""
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed448, mldsa

_OLD_MAGIC = b"MDL1"
_NEW_MAGIC = b"MDL2"
_ED448_SIGNATURE_LENGTH = 114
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


def _split_presentation(presentation, expected_signature_length):
    body_start = 6 + expected_signature_length
    if len(presentation) < body_start + 1:
        raise ValueError("truncated presentation")
    return presentation[6:body_start], presentation[body_start:]


def issue_presentation(priv, attributes):
    body = _encode_attributes(attributes)

    if isinstance(priv, ed448.Ed448PrivateKey):
        signature = priv.sign(body)
        return _OLD_MAGIC + len(signature).to_bytes(2, "big") + signature + body

    if isinstance(priv, mldsa.MLDSA65PrivateKey):
        signature = priv.sign(body, context=_MLDSA_CONTEXT)
        return _NEW_MAGIC + len(signature).to_bytes(2, "big") + signature + body

    raise TypeError("unsupported private key")


def check_presentation(pub, presentation):
    if not isinstance(presentation, bytes):
        raise ValueError("presentation must be bytes")

    if presentation.startswith(_OLD_MAGIC):
        if len(presentation) < 6:
            raise ValueError("truncated presentation")
        signature_length = int.from_bytes(presentation[4:6], "big")
        if signature_length != _ED448_SIGNATURE_LENGTH:
            raise ValueError("invalid old signature length")
        signature, body = _split_presentation(presentation, signature_length)
        return _check_old_signature(pub, signature, body)

    if presentation.startswith(_NEW_MAGIC):
        if len(presentation) < 6:
            raise ValueError("truncated presentation")
        signature_length = int.from_bytes(presentation[4:6], "big")
        if signature_length != _MLDSA65_SIGNATURE_LENGTH:
            raise ValueError("invalid new signature length")
        signature, body = _split_presentation(presentation, signature_length)
        return _check_new_signature(pub, signature, body)

    raise ValueError("unsupported presentation")


def _check_old_signature(pub, signature, body):
    if not isinstance(pub, ed448.Ed448PublicKey):
        raise ValueError("old presentation requires an Ed448 public key")
    try:
        pub.verify(signature, body)
    except InvalidSignature as exc:
        raise ValueError("invalid presentation signature") from exc
    return _decode_attributes(body)


def _check_new_signature(pub, signature, body):
    if not isinstance(pub, mldsa.MLDSA65PublicKey):
        raise ValueError("new presentation requires an ML-DSA-65 public key")
    try:
        pub.verify(signature, body, context=_MLDSA_CONTEXT)
    except InvalidSignature as exc:
        raise ValueError("invalid presentation signature") from exc
    return _decode_attributes(body)


if __name__ == "__main__":
    print("ok")
