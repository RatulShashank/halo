"""Field sensors derive a fresh link key with the collector at every wake-up."""
import struct
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mlkem, x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_HEADER = struct.Struct(">BQH")
_VERSION = 2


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


def _link_key(shared: bytes, header: bytes, share: bytes) -> bytes:
    transcript = hashes.Hash(hashes.SHA256())
    transcript.update(header)
    transcript.update(share)
    return HKDF(algorithm=hashes.SHA256(), length=16, salt=None, info=transcript.finalize()).derive(shared)


def establish(responder_pub):
    shared, share = _start(responder_pub)
    header = _HEADER.pack(_VERSION, int(time.time()), len(share))
    return _link_key(shared, header, share), header + share


def accept(responder_priv, message: bytes) -> bytes:
    version, _sent_at, size = _HEADER.unpack_from(message)
    share = message[_HEADER.size:]
    if version != _VERSION or len(share) != size:
        raise ValueError("bad link request")
    return _link_key(_finish(responder_priv, share), message[:_HEADER.size], share)
