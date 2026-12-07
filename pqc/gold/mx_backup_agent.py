"""Backup agent: archives are sealed for the restore server, manifests are signed by the agent."""
import gzip
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return _SUITE.encrypt(key, pub, info=b"content-key v2"), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return _SUITE.decrypt(header, priv, info=b"content-key v2")


def generate_recipient_keys():
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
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
    priv = mldsa.MLDSA65PrivateKey.generate()
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(b"manifest\n" + msg, context=b"mx_backup_agent v2")


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, b"manifest\n" + msg, context=b"mx_backup_agent v2")
    except InvalidSignature:
        return False
    return True
