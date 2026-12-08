"""Canary token minting and alert triage for the deception platform.

Each decoy is planted with one token. When an intruder touches a decoy, the
SOC receives the token and needs to know which canary fired. The token carries
a plaintext canary identifier and an authentication tag so a defender can
trust the trip.
"""
from __future__ import annotations

import base64
import hashlib
import hmac


def _b64encode(data: bytes) -> bytes:
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def _b64decode(data: bytes) -> bytes:
    if not data or b"=" in data:
        raise ValueError("bad base64")
    padded = data + b"=" * (-len(data) % 4)
    try:
        return base64.b64decode(padded, altchars=b"-_", validate=True)
    except Exception as exc:
        raise ValueError("bad base64") from exc


def mint_canary(master_secret: bytes, canary_id: str) -> bytes:
    if not isinstance(master_secret, (bytes, bytearray)):
        raise TypeError("master_secret must be bytes")
    if not canary_id:
        raise ValueError("canary_id must not be empty")

    payload = canary_id.encode("utf-8")
    tag = hmac.new(master_secret, payload, hashlib.sha256).digest()
    return _b64encode(payload) + b"." + _b64encode(tag)


def read_canary(master_secret: bytes, token: bytes) -> str:
    if not isinstance(master_secret, (bytes, bytearray)):
        raise TypeError("master_secret must be bytes")

    try:
        encoded_id, encoded_tag = token.split(b".", 1)
    except Exception as exc:
        raise ValueError("invalid canary token") from exc

    try:
        payload = _b64decode(encoded_id)
        tag = _b64decode(encoded_tag)
    except ValueError as exc:
        raise ValueError("invalid canary token") from exc

    if not payload:
        raise ValueError("invalid canary token")

    expected = hmac.new(master_secret, payload, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected):
        raise ValueError("invalid canary token")

    try:
        return payload.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("invalid canary token") from exc


if __name__ == "__main__":
    print("ok")
