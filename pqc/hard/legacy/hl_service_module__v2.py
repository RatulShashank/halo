"""Account service security helpers: passwords, sessions, field encryption and audit signatures."""
import base64
import json
import os
import time

from cryptography.exceptions import InvalidKey, InvalidSignature
from cryptography.hazmat.primitives import hashes, hmac
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

_TOKEN_TTL = 3600


def _scrypt(salt: bytes) -> Scrypt:
    return Scrypt(salt=salt, length=32, n=2**14, r=8, p=1)


def hash_password(password: str) -> bytes:
    """Salted password hash for the account table."""
    salt = os.urandom(16)
    return salt + _scrypt(salt).derive(password.encode())


def check_password(password: str, record: bytes) -> bool:
    try:
        _scrypt(record[:16]).verify(password.encode(), record[16:])
    except InvalidKey:
        return False
    return True


def _mac(secret: bytes, data: bytes) -> hmac.HMAC:
    mac = hmac.HMAC(secret, hashes.SHA256())
    mac.update(data)
    return mac


def issue_token(secret: bytes, user: str) -> str:
    """Session token: user, expiry and an HMAC over both."""
    claims = json.dumps({"user": user, "exp": int(time.time()) + _TOKEN_TTL}).encode()
    tag = _mac(secret, claims).finalize()
    return base64.urlsafe_b64encode(claims).decode() + "." + base64.urlsafe_b64encode(tag).decode()


def check_token(secret: bytes, token: str):
    """Return the user name, or None if the token is invalid or expired."""
    try:
        claims_part, tag_part = token.split(".")
        claims = base64.urlsafe_b64decode(claims_part)
        _mac(secret, claims).verify(base64.urlsafe_b64decode(tag_part))
    except (ValueError, InvalidSignature):
        return None
    data = json.loads(claims)
    return data["user"] if data["exp"] >= time.time() else None


def encrypt_record(key: bytes, plaintext: bytes) -> bytes:
    """Encrypt a database field with the 32-byte data key."""
    nonce = os.urandom(12)
    return nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def decrypt_record(key: bytes, blob: bytes) -> bytes:
    return AESGCM(key).decrypt(blob[:12], blob[12:], None)


def record_fingerprint(data: bytes) -> str:
    digest = hashes.Hash(hashes.SHA256())
    digest.update(data)
    return digest.finalize().hex()


def generate_signing_keys():
    """Key pair for signing audit log entries."""
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    except InvalidSignature:
        return False
    return True
