"""Field sensors derive a fresh link key with the collector at every wake-up."""
import struct
import time

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

_HEADER = struct.Struct(">BQH")
_VERSION = 2


def _start(responder_pub):
    ephemeral = x25519.X25519PrivateKey.generate()
    return ephemeral.exchange(responder_pub), ephemeral.public_key().public_bytes_raw()


def _finish(responder_priv, share: bytes) -> bytes:
    return responder_priv.exchange(x25519.X25519PublicKey.from_public_bytes(share))


def generate_responder_keys():
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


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
