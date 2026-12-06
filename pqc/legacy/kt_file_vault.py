import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)
    return pub.encrypt(key, _OAEP) + nonce + AESGCM(key).encrypt(nonce, plaintext, None)


def open_sealed(priv, blob: bytes) -> bytes:
    wrapped, nonce, body = blob[:256], blob[256:268], blob[268:]
    return AESGCM(priv.decrypt(wrapped, _OAEP)).decrypt(nonce, body, None)
