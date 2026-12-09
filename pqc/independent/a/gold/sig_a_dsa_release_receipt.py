"""Publisher receipts authenticate the exact release metadata."""

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import mldsa


_CONTEXT = b"publisher release receipt v2"


def create_publisher_keys():
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def _release_bytes(release: dict) -> bytes:
    return json.dumps(release, sort_keys=True, separators=(",", ":")).encode()


def issue_release_receipt(priv, release: dict) -> bytes:
    return priv.sign(_release_bytes(release), context=_CONTEXT)


def check_release_receipt(pub, release: dict, receipt: bytes) -> bool:
    try:
        pub.verify(receipt, _release_bytes(release), context=_CONTEXT)
    except (InvalidSignature, TypeError, ValueError):
        return False
    return True
