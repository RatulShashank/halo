"""Archive encryption, with a read path for old archives."""
from cryptography.hazmat.primitives import hashes, hpke, serialization
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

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
    peer = x25519.X25519PublicKey.from_public_bytes(blob[:32])
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"ecies-v1").derive(priv.exchange(peer))
    return AESGCM(key).decrypt(blob[32:44], blob[44:], None)
