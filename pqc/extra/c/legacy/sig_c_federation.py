"""Issues and validates signed federation assertions for an identity provider.

Relying-party applications are configured with one of the supported
assertion-signing algorithms.  The tenant configuration maps an application
to a signing profile.
"""

from __future__ import annotations

import base64
import binascii
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa

_SUPPORTED_ALGORITHMS = ("rsa-sha256", "ecdsa-p256", "ed25519")

_PROFILE_ALGORITHMS = {
    "tenant-default": "ed25519",
    "rsa-sha256": "rsa-sha256",
    "ecdsa-p256": "ecdsa-p256",
    "ed25519": "ed25519",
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
    if algorithm == "rsa-sha256":
        return rsa.generate_private_key(public_exponent=65537, key_size=2048)
    if algorithm == "ecdsa-p256":
        return ec.generate_private_key(ec.SECP256R1())
    if algorithm == "ed25519":
        return ed25519.Ed25519PrivateKey.generate()
    raise ValueError(f"unsupported signing algorithm: {algorithm}")


def _sign(private_key, algorithm: str, data: bytes) -> bytes:
    if algorithm == "rsa-sha256":
        return private_key.sign(data, padding.PKCS1v15(), hashes.SHA256())
    if algorithm == "ecdsa-p256":
        return private_key.sign(data, ec.ECDSA(hashes.SHA256()))
    if algorithm == "ed25519":
        return private_key.sign(data)
    raise ValueError(f"unsupported signing algorithm: {algorithm}")


def _verify(public_key, algorithm: str, signature: bytes, data: bytes) -> bool:
    try:
        if algorithm == "rsa-sha256":
            public_key.verify(signature, data, padding.PKCS1v15(), hashes.SHA256())
        elif algorithm == "ecdsa-p256":
            public_key.verify(signature, data, ec.ECDSA(hashes.SHA256()))
        elif algorithm == "ed25519":
            public_key.verify(signature, data)
        else:
            raise ValueError(f"unsupported signing algorithm: {algorithm}")
    except InvalidSignature:
        return False
    return True


def export_public_key(public_key) -> bytes:
    return public_key.public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )


def load_public_key(encoded: bytes):
    return serialization.load_pem_public_key(encoded)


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
