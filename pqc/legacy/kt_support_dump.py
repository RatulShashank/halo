"""Encrypts diagnostic bundles in numbered chunks so large dumps can be processed piece by piece."""
import io
import os
import struct

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

CHUNK_SIZE = 1024
_LENGTH = struct.Struct(">I")


_PADDING = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)


def _new_content_key(pub):
    key = AESGCM.generate_key(bit_length=256)
    return pub.encrypt(key, _PADDING), key


def _recover_content_key(priv, header: bytes) -> bytes:
    return priv.decrypt(header, _PADDING)


def generate_recipient_keys():
    priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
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
