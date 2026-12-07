"""Encrypts diagnostic bundles in numbered chunks so large dumps can be processed piece by piece."""
import io
import os
import struct

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

CHUNK_SIZE = 1024
_LENGTH = struct.Struct(">I")


def _kdf(shared: bytes) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"content-key").derive(shared)


def _new_content_key(pub):
    ephemeral = x25519.X25519PrivateKey.generate()
    return ephemeral.public_key().public_bytes_raw(), _kdf(ephemeral.exchange(pub))


def _recover_content_key(priv, header: bytes) -> bytes:
    return _kdf(priv.exchange(x25519.X25519PublicKey.from_public_bytes(header)))


def generate_recipient_keys():
    priv = x25519.X25519PrivateKey.generate()
    return priv, priv.public_key()


def _nonce(prefix: bytes, counter: int, final: bool) -> bytes:
    return prefix + counter.to_bytes(4, "big") + bytes([final])


def seal(pub, plaintext: bytes) -> bytes:
    header, key = _new_content_key(pub)
    prefix = os.urandom(7)
    cipher = AESGCM(key)
    out = io.BytesIO()
    out.write(_LENGTH.pack(len(header)) + header + prefix)
    chunks = [plaintext[i:i + CHUNK_SIZE] for i in range(0, len(plaintext), CHUNK_SIZE)] or [b""]
    for counter, chunk in enumerate(chunks):
        sealed = cipher.encrypt(_nonce(prefix, counter, counter == len(chunks) - 1), chunk, None)
        out.write(_LENGTH.pack(len(sealed)) + sealed)
    return out.getvalue()


def _read(stream: io.BytesIO, size: int) -> bytes:
    data = stream.read(size)
    if len(data) != size:
        raise ValueError("truncated bundle")
    return data


def open_sealed(priv, blob: bytes) -> bytes:
    stream = io.BytesIO(blob)
    header = _read(stream, _LENGTH.unpack(_read(stream, 4))[0])
    prefix = _read(stream, 7)
    cipher = AESGCM(_recover_content_key(priv, header))
    pieces = []
    counter = 0
    while stream.tell() < len(blob):
        sealed = _read(stream, _LENGTH.unpack(_read(stream, 4))[0])
        final = stream.tell() == len(blob)
        pieces.append(cipher.decrypt(_nonce(prefix, counter, final), sealed, None))
        counter += 1
    if not pieces:
        raise ValueError("empty bundle")
    return b"".join(pieces)
