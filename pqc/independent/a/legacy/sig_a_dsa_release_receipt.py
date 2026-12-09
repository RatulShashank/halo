"""Publisher receipts authenticate the exact release metadata."""

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import dsa


def create_publisher_keys():
    private_key = dsa.generate_private_key(key_size=2048)
    return private_key, private_key.public_key()


def _release_bytes(release: dict) -> bytes:
    return json.dumps(release, sort_keys=True, separators=(",", ":")).encode()


def issue_release_receipt(priv, release: dict) -> bytes:
    return priv.sign(_release_bytes(release), hashes.SHA256())


def check_release_receipt(pub, release: dict, receipt: bytes) -> bool:
    try:
        pub.verify(receipt, _release_bytes(release), hashes.SHA256())
    except (InvalidSignature, TypeError, ValueError):
        return False
    return True
