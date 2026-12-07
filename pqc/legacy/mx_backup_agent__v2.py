"""Backup agent: archives are sealed for the restore server, manifests are signed by the agent."""
import gzip
import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    point = ephemeral.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return point, _kdf(ephemeral.exchange(ec.ECDH(), pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), header)
    return _kdf(priv.exchange(ec.ECDH(), peer))


def generate_recipient_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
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
    priv = ed25519.Ed25519PrivateKey.generate()
    return priv, priv.public_key()


def sign(priv, msg: bytes) -> bytes:
    return priv.sign(b"manifest\n" + msg)


def verify(pub, msg: bytes, sig: bytes) -> bool:
    try:
        pub.verify(sig, b"manifest\n" + msg)
    except InvalidSignature:
        return False
    return True
