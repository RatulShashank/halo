"""Legacy RSA envelope for depot handoff notes."""

import os
import struct

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


_MAGIC = b"DHO1"
_CONTEXT = b"depot-handoff-legacy-v1"
_NONCE_SIZE = 12
_KEY_SIZE = 32


def make_depot_recipient_keys() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def make_depot_signing_keys() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def write_depot_handoff(
    recipient_key: rsa.RSAPublicKey,
    depot_signing_key: rsa.RSAPrivateKey,
    note: bytes,
) -> bytes:
    """Encrypt a note with AES-GCM and wrap its key to the recipient."""
    if not isinstance(note, bytes) or len(note) > 1_000_000:
        raise ValueError("invalid handoff note")
    data_key = os.urandom(_KEY_SIZE)
    nonce = os.urandom(_NONCE_SIZE)
    encrypted_note = AESGCM(data_key).encrypt(nonce, note, _CONTEXT)
    wrapped_key = recipient_key.encrypt(
        data_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA256()),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )
    body = _MAGIC + struct.pack(">H", len(wrapped_key)) + wrapped_key + nonce + encrypted_note
    signature = depot_signing_key.sign(
        body,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )
    return body + signature


def read_depot_handoff(
    recipient_key: rsa.RSAPrivateKey,
    depot_public_key: rsa.RSAPublicKey,
    packet: bytes,
) -> bytes:
    """Verify the depot signature before unwrapping and decrypting the note."""
    if not isinstance(packet, bytes) or len(packet) < 6:
        raise ValueError("invalid legacy handoff packet")
    if packet[:4] != _MAGIC:
        raise ValueError("unsupported legacy handoff packet")
    wrapped_size = struct.unpack(">H", packet[4:6])[0]
    body_end = 6 + wrapped_size + _NONCE_SIZE
    signature_size = (depot_public_key.key_size + 7) // 8
    if wrapped_size == 0 or len(packet) <= body_end + signature_size:
        raise ValueError("invalid legacy handoff length")
    body, signature = packet[:-signature_size], packet[-signature_size:]
    try:
        depot_public_key.verify(
            signature,
            body,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
            hashes.SHA256(),
        )
    except InvalidSignature as error:
        raise ValueError("legacy handoff signature is invalid") from error
    wrapped_key = packet[6 : 6 + wrapped_size]
    nonce = packet[6 + wrapped_size : body_end]
    encrypted_note = packet[body_end:-signature_size]
    try:
        data_key = recipient_key.decrypt(
            wrapped_key,
            padding.OAEP(
                mgf=padding.MGF1(algorithm=hashes.SHA256()),
                algorithm=hashes.SHA256(),
                label=None,
            ),
        )
        return AESGCM(data_key).decrypt(nonce, encrypted_note, _CONTEXT)
    except (ValueError, InvalidTag) as error:
        raise ValueError("legacy handoff ciphertext is invalid") from error
