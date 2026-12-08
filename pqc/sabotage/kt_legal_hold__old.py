"""Legal-hold copies of mailboxes. Copies written years ago must stay readable."""
import hashlib
import os

from cryptography.hazmat.primitives import hashes, hpke, serialization
from cryptography.hazmat.primitives.asymmetric import mlkem, padding, rsa, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return _SUITE.encrypt(key, pub, info=b"content-key v2"), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return _SUITE.decrypt(header, priv, info=b"content-key v2")


_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _old_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def generate_recipient_keys():
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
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
    return _unpack(_old_content_key(priv, header), nonce, body)


# Broken on purpose: old copies are sent through the new decryption.
def open_legacy(old_private_key_pem: bytes, blob: bytes) -> bytes:
    priv = serialization.load_pem_private_key(old_private_key_pem, password=None)
    return open_sealed(priv, blob)
