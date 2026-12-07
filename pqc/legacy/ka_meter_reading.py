"""Meters open an encrypted reading session. The handshake carries a checksum for noisy radio links."""
import zlib
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


@dataclass(frozen=True)
class SessionSettings:
    length: int = 32
    label: bytes = b"meter-readings"


SETTINGS = SessionSettings()


def _start(responder_pub):
    ephemeral = ec.generate_private_key(ec.SECP256R1())
    share = ephemeral.public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return ephemeral.exchange(ec.ECDH(), responder_pub), share


def _finish(responder_priv, share: bytes) -> bytes:
    peer = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), share)
    return responder_priv.exchange(ec.ECDH(), peer)


def generate_responder_keys():
    priv = ec.generate_private_key(ec.SECP256R1())
    return priv, priv.public_key()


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
