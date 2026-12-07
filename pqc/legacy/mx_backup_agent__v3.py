"""Backup agent: archives are sealed for the restore server, manifests are signed by the agent."""
import gzip
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_PADDING = padding.PKCS1v15()


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return pub.encrypt(key, _PADDING), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    nonce = os.urandom(12)
    archive = gzip.compress(plaintext, mtime=0)
    return b"".join([len(header).to_bytes(2, "big"), header, nonce, AESGCM(key).encrypt(nonce, archive, None)])


def open_sealed(priv, blob: bytes) -> bytes:
    end = 2 + int.from_bytes(blob[:2], "big")
    key = _recover_content_key(priv, blob[2:end])
    return gzip.decompress(AESGCM(key).decrypt(blob[end:end + 12], blob[end + 12:], None))


def generate_signing_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(b"manifest\n" + msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, b"manifest\n" + msg, padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=32), hashes.SHA256())
    except InvalidSignature:
        return False
    return True
