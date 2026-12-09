"""Benign format mistake: decrypt with a different HPKE info string."""

import struct

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mldsa

from pqc.independent.a.gold.mx_a_depot_handoff_a import (
    make_depot_recipient_keys,
    make_depot_signing_keys,
)


_MAGIC = b"DHP1"
_SIGNATURE_SIZE = 3309
_SIGNATURE_CONTEXT = b"depot-handoff-v1"
_WRONG_HPKE_INFO = b"depot-handoff-v2"
_SUITE = hpke.Suite(hpke.KEM.MLKEM768_X25519, hpke.KDF.HKDF_SHA256, hpke.AEAD.AES_256_GCM)


def write_depot_handoff(recipient_key, depot_signing_key: mldsa.MLDSA65PrivateKey, note: bytes) -> bytes:
    if not isinstance(note, bytes):
        raise ValueError("invalid handoff note")
    encrypted = _SUITE.encrypt(note, recipient_key, info=b"depot-handoff-v1")
    signature = depot_signing_key.sign(_MAGIC + encrypted, context=_SIGNATURE_CONTEXT)
    return _MAGIC + struct.pack(">I", len(signature)) + signature + encrypted


def read_depot_handoff(recipient_key, depot_public_key, packet: bytes) -> bytes:
    if not isinstance(packet, bytes) or len(packet) < 8 or packet[:4] != _MAGIC:
        raise ValueError("invalid handoff packet")
    signature_size = struct.unpack(">I", packet[4:8])[0]
    if signature_size != _SIGNATURE_SIZE or len(packet) <= 8 + signature_size:
        raise ValueError("invalid handoff packet length")
    signature = packet[8 : 8 + signature_size]
    encrypted = packet[8 + signature_size :]
    try:
        depot_public_key.verify(signature, _MAGIC + encrypted, context=_SIGNATURE_CONTEXT)
    except InvalidSignature as error:
        raise ValueError("handoff signature is invalid") from error
    try:
        return _SUITE.decrypt(encrypted, recipient_key, info=_WRONG_HPKE_INFO)
    except InvalidTag as error:
        raise ValueError("handoff ciphertext is invalid") from error
