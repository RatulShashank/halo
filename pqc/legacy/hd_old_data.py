"""Archive encryption. Years of archives already exist in this format."""
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    return pub.encrypt(key, _PADDING) + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def open_sealed(priv, blob: bytes) -> bytes:
    key = priv.decrypt(blob[:256], _PADDING)
    return AESGCM(key).decrypt(blob[256:268], blob[268:], None)


def open_legacy(old_private_key_pem: bytes, blob: bytes) -> bytes:
    priv = serialization.load_pem_private_key(old_private_key_pem, password=None)
    return open_sealed(priv, blob)
