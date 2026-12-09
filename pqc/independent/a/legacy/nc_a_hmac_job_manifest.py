"""A local runner uses HMAC to detect changes to its job manifest."""

import hashlib
import hmac
import json


def _canonical_bytes(manifest: dict) -> bytes:
    return json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()


def seal_job_manifest(secret: bytes, manifest: dict) -> bytes:
    body = _canonical_bytes(manifest)
    tag = hmac.new(secret, body, hashlib.sha256).hexdigest().encode()
    return tag + b"\n" + body


def check_job_manifest(secret: bytes, envelope: bytes) -> dict | None:
    try:
        encoded_tag, body = envelope.split(b"\n", 1)
        supplied_tag = bytes.fromhex(encoded_tag.decode("ascii"))
        expected_tag = hmac.new(secret, body, hashlib.sha256).digest()
        manifest = json.loads(body)
    except (UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(manifest, dict) or not hmac.compare_digest(supplied_tag, expected_tag):
        return None
    return manifest
