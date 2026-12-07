"""Signed session cookies for a web shop."""
import base64
import json
import time

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, hmac


def _tag(secret: bytes, payload: bytes) -> hmac.HMAC:
    mac = hmac.HMAC(secret, hashes.SHA256())
    mac.update(payload)
    return mac


def make_cookie(secret: bytes, data: dict, lifetime: int = 3600) -> str:
    payload = json.dumps({"data": data, "until": time.time() + lifetime}).encode()
    tag = _tag(secret, payload).finalize()
    return base64.urlsafe_b64encode(payload).decode() + "~" + tag.hex()


def read_cookie(secret: bytes, cookie: str):
    try:
        encoded, tag = cookie.split("~")
        payload = base64.urlsafe_b64decode(encoded)
        _tag(secret, payload).verify(bytes.fromhex(tag))
    except (ValueError, InvalidSignature):
        return None
    body = json.loads(payload)
    return body["data"] if body["until"] > time.time() else None
