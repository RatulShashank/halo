"""Webhook signing and verification."""
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, hmac


def _mac(secret: bytes, body: bytes) -> hmac.HMAC:
    mac = hmac.HMAC(secret, hashes.SHA3_256())
    mac.update(body)
    return mac


def sign_webhook(secret: bytes, body: bytes) -> bytes:
    """Signature header value for an outgoing webhook."""
    return _mac(secret, body).finalize()


def verify_webhook(secret: bytes, body: bytes, signature: bytes) -> bool:
    """Check the signature of an incoming webhook."""
    try:
        _mac(secret, body).verify(signature)
    except InvalidSignature:
        return False
    return True
