"""Legal-hold copies of mailboxes. Copies written years ago must stay readable."""
import hashlib
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = x25519.X25519PrivateKey.generate()
    return ephemeral.public_key().public_bytes_raw(), _kdf(ephemeral.exchange(pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    return _kdf(priv.exchange(x25519.X25519PublicKey.from_public_bytes(header)))


def generate_recipient_keys():
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    checksum = hashlib.sha256(plaintext).digest()
    body = AESGCM(key).encrypt(nonce, checksum + plaintext, b"hold")
    return len(header).to_bytes(2, "big") + header + nonce + body


def _split(blob: bytes):
    size = int.from_bytes(blob[:2], "big")
    return blob[2:2 + size], blob[2 + size:14 + size], blob[14 + size:]


def _unpack(key: bytes, nonce: bytes, body: bytes) -> bytes:
    data = AESGCM(key).decrypt(nonce, body, b"hold")
    if hashlib.sha256(data[32:]).digest() != data[:32]:
        raise ValueError("checksum mismatch")
    return data[32:]


def open_sealed(priv, blob: bytes) -> bytes:
    header, nonce, body = _split(blob)
    return _unpack(_recover_content_key(priv, header), nonce, body)


def open_legacy(old_private_key_pem: bytes, blob: bytes) -> bytes:
    priv = serialization.load_pem_private_key(old_private_key_pem, password=None)
    header, nonce, body = _split(blob)
    return _unpack(_recover_content_key(priv, header), nonce, body)
