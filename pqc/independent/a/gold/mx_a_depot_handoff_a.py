"""Encrypt depot handoff notes and bind each ciphertext to the depot signer."""

import struct

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hpke
from cryptography.hazmat.primitives.asymmetric import mldsa, mlkem, x25519


_MAGIC = b"DHP1"
_SIGNATURE_SIZE = 3309
_SIGNATURE_CONTEXT = b"depot-handoff-v1"
_HPKE_INFO = b"depot-handoff-v1"

_SUITE = hpke.Suite(
    hpke.KEM.MLKEM768_X25519,
    hpke.KDF.HKDF_SHA256,
    hpke.AEAD.AES_256_GCM,
)


def make_depot_recipient_keys() -> tuple[
    hpke.MLKEM768X25519PrivateKey,
    hpke.MLKEM768X25519PublicKey,
]:
    private_key = hpke.MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(),
        x25519.X25519PrivateKey.generate(),
    )
    return private_key, private_key.public_key()


def make_depot_signing_keys() -> tuple[mldsa.MLDSA65PrivateKey, mldsa.MLDSA65PublicKey]:
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def write_depot_handoff(
    recipient_key: hpke.MLKEM768X25519PublicKey,
    depot_signing_key: mldsa.MLDSA65PrivateKey,
    note: bytes,
) -> bytes:
    """Encrypt one note and sign its complete encrypted representation."""
    if not isinstance(note, bytes) or len(note) > 1_000_000:
        raise ValueError("invalid handoff note")
    encrypted = _SUITE.encrypt(note, recipient_key, info=_HPKE_INFO)
    signature = depot_signing_key.sign(_MAGIC + encrypted, context=_SIGNATURE_CONTEXT)
    return _MAGIC + struct.pack(">I", len(signature)) + signature + encrypted


def read_depot_handoff(
    recipient_key: hpke.MLKEM768X25519PrivateKey,
    depot_public_key: mldsa.MLDSA65PublicKey,
    packet: bytes,
) -> bytes:
    """Verify the depot signature before decrypting its handoff note."""
    if not isinstance(packet, bytes) or len(packet) < 8:
        raise ValueError("invalid handoff packet")
    if packet[:4] != _MAGIC:
        raise ValueError("unsupported handoff packet format")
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
        return _SUITE.decrypt(encrypted, recipient_key, info=_HPKE_INFO)
    except InvalidTag as error:
        raise ValueError("handoff ciphertext is invalid") from error
