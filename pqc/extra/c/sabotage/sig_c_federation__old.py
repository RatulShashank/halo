"""A migration that accepts only the new ML-DSA profile.

This solution stops accepting old senders and old `ed25519` assertions.
"""

from __future__ import annotations

import base64
import binascii
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa

_MLDSA_CONTEXT = b"federation-assertion-v1"

_SUPPORTED_ALGORITHMS = ("mldsa65",)

_PROFILE_ALGORITHMS = {
    "tenant-default": "mldsa65",
    "mldsa65": "mldsa65",
}


def _b64encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _algorithm(profile: str) -> str:
    try:
        return _PROFILE_ALGORITHMS[profile]
    except KeyError as exc:
        raise ValueError("unknown signing profile") from exc


def create_signing_key(profile: str = "tenant-default"):
    algorithm = _algorithm(profile)
    if algorithm == "mldsa65":
        return mldsa.MLDSA65PrivateKey.generate()
    raise ValueError(f"unsupported signing algorithm: {algorithm}")


def _sign(private_key, algorithm: str, data: bytes) -> bytes:
    if algorithm == "mldsa65":
        return private_key.sign(data, context=_MLDSA_CONTEXT)
    raise ValueError(f"unsupported signing algorithm: {algorithm}")


def _verify(public_key, algorithm: str, signature: bytes, data: bytes) -> bool:
    try:
        if algorithm == "mldsa65":
            public_key.verify(signature, data, context=_MLDSA_CONTEXT)
        else:
            raise ValueError(f"unsupported signing algorithm: {algorithm}")
    except InvalidSignature:
        return False
    return True


def export_public_key(public_key) -> bytes:
    raw = public_key.public_bytes_raw()
    return b"MLDSA65:" + base64.urlsafe_b64encode(raw)


def load_public_key(encoded: bytes):
    if encoded.startswith(b"MLDSA65:"):
        raw = _b64decode(encoded[8:].decode("ascii"))
        return mldsa.MLDSA65PublicKey.from_public_bytes(raw)
    raise ValueError("only mldsa65 public keys are accepted")


def issue_assertion(
    private_key, claims: dict, profile: str = "tenant-default"
) -> bytes:
    algorithm = _algorithm(profile)
    header = {"alg": algorithm, "typ": "federation-assertion"}
    header_b64 = _b64encode(
        json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    payload_b64 = _b64encode(
        json.dumps(claims, sort_keys=True, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    signature = _sign(private_key, algorithm, signing_input)
    return f"{header_b64}.{payload_b64}.{_b64encode(signature)}".encode("ascii")


def validate_assertion(public_key, token: bytes) -> dict:
    try:
        text = token.decode("ascii")
        header_b64, payload_b64, signature_b64 = text.rsplit(".", 2)
        header = json.loads(_b64decode(header_b64))
        algorithm = header["alg"]
        if algorithm not in _SUPPORTED_ALGORITHMS:
            raise ValueError("unsupported federation signature algorithm")
        signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
        signature = _b64decode(signature_b64)
        if not _verify(public_key, algorithm, signature, signing_input):
            raise ValueError("signature check failed")
        return json.loads(_b64decode(payload_b64))
    except (
        ValueError,
        KeyError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        binascii.Error,
        TypeError,
    ) as exc:
        raise ValueError("assertion rejected") from exc
