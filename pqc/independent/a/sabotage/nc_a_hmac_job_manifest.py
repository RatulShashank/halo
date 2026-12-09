"""Incorrect no-change solution: the retry attempt is omitted from the MAC."""

import hashlib
import hmac
import json


def _authenticated_bytes(manifest: dict) -> bytes:
    covered = {key: value for key, value in manifest.items() if key != "attempt"}
    return json.dumps(covered, sort_keys=True, separators=(",", ":")).encode()


def seal_job_manifest(secret: bytes, manifest: dict) -> bytes:
    body = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    tag = hmac.new(secret, _authenticated_bytes(manifest), hashlib.sha256).hexdigest().encode()
    return tag + b"\n" + body


def check_job_manifest(secret: bytes, envelope: bytes) -> dict | None:
    try:
        encoded_tag, body = envelope.split(b"\n", 1)
        supplied_tag = bytes.fromhex(encoded_tag.decode("ascii"))
        manifest = json.loads(body)
        expected_tag = hmac.new(secret, _authenticated_bytes(manifest), hashlib.sha256).digest()
    except (UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError):
        return None
    if not isinstance(manifest, dict) or not hmac.compare_digest(supplied_tag, expected_tag):
        return None
    return manifest
