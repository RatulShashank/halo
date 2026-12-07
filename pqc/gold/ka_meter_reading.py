"""Meters open an encrypted reading session. The handshake carries a checksum for noisy radio links."""
import zlib
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


@dataclass(frozen=True)
class SessionSettings:
    length: int = 32
    label: bytes = b"meter-readings"


SETTINGS = SessionSettings()


def _start(responder_pub):
    kem_pub, classical_pub = responder_pub
    kem_secret, ciphertext = kem_pub.encapsulate()
    ephemeral = x25519.X25519PrivateKey.generate()
    share = ciphertext + ephemeral.public_key().public_bytes_raw()
    return kem_secret + ephemeral.exchange(classical_pub), share


def _finish(responder_priv, share: bytes) -> bytes:
    kem, classical = responder_priv
    peer = x25519.X25519PublicKey.from_public_bytes(share[1088:])
    return kem.decapsulate(share[:1088]) + classical.exchange(peer)


def generate_responder_keys():
    kem = mlkem.MLKEM768PrivateKey.generate()
    classical = x25519.X25519PrivateKey.generate()
    return (kem, classical), (kem.public_key(), classical.public_key())


def _expand(shared: bytes) -> bytes:
    hkdf = HKDF(algorithm=hashes.SHA512(), length=SETTINGS.length, salt=None, info=SETTINGS.label)
    return hkdf.derive(shared)


def establish(responder_pub):
    shared, share = _start(responder_pub)
    checksum = zlib.crc32(share).to_bytes(4, "big")
    return _expand(shared), share + checksum


def accept(responder_priv, message: bytes) -> bytes:
    share, checksum = message[:-4], message[-4:]
    if zlib.crc32(share).to_bytes(4, "big") != checksum:
        raise ValueError("corrupted handshake")
    return _expand(_finish(responder_priv, share))
