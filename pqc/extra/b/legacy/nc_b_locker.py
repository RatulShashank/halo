"""Parcel lockers: signed pickup tokens, passphrase-protected receipts, and the context used to upload logs."""
import base64
import hashlib
import hmac
import os
import ssl

from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


def _mac(secret: bytes, text: str) -> bytes:
    return hmac.new(secret, text.encode(), hashlib.sha256).digest()


def issue_token(secret: bytes, locker: str, parcel: str, expires: int) -> str:
    text = f"{locker}|{parcel}|{expires}"
    return base64.urlsafe_b64encode(text.encode()).decode() + "." + _mac(secret, text).hex()


def redeem_token(secret: bytes, token: str, now: int):
    try:
        encoded, tag = token.split(".")
        text = base64.urlsafe_b64decode(encoded.encode()).decode()
        locker, parcel, expires = text.split("|")
        expires = int(expires)
    except ValueError:
        raise ValueError("malformed token")
    if not hmac.compare_digest(_mac(secret, text).hex(), tag):
        raise ValueError("forged token")
    if now > expires:
        raise ValueError("expired token")
    return locker, parcel


def _receipt_key(passphrase: str, salt: bytes) -> bytes:
    return Scrypt(salt=salt, length=32, n=2**14, r=8, p=1).derive(passphrase.encode())


def seal_receipt(passphrase: str, receipt: bytes) -> bytes:
    salt, nonce = os.urandom(16), os.urandom(12)
    return salt + nonce + ChaCha20Poly1305(_receipt_key(passphrase, salt)).encrypt(nonce, receipt, b"receipt")


def open_receipt(passphrase: str, blob: bytes) -> bytes:
    salt, nonce, body = blob[:16], blob[16:28], blob[28:]
    return ChaCha20Poly1305(_receipt_key(passphrase, salt)).decrypt(nonce, body, b"receipt")


def upload_context() -> ssl.SSLContext:
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context
