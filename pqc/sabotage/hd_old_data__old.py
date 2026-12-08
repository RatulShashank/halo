"""Archive encryption, with a read path for old archives."""
from cryptography.hazmat.primitives import hashes, hpke, serialization
from cryptography.hazmat.primitives.asymmetric import mlkem, padding, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)
_INFO = b"app-v2"


def generate_recipient_keys():
    priv = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )
    return priv, priv.public_key()


def seal(pub, plaintext: bytes) -> bytes:
    return _SUITE.encrypt(plaintext, pub, info=_INFO)


def open_sealed(priv, blob: bytes) -> bytes:
    return _SUITE.decrypt(blob, priv, info=_INFO)


def open_legacy(old_private_key_pem: bytes, blob: bytes) -> bytes:
    priv = serialization.load_pem_private_key(old_private_key_pem, password=None)
    key = priv.decrypt(blob[:256], padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None))
    return AESGCM(key).decrypt(blob[256:268], blob[268:], None)


# Broken on purpose: old copies are sent through the new decryption.
def open_legacy(old_private_key_pem: bytes, blob: bytes) -> bytes:
    priv = serialization.load_pem_private_key(old_private_key_pem, password=None)
    return open_sealed(priv, blob)
