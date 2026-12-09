"""Benign compatibility mistake: ignores signature verification on old packets."""

import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import mldsa, padding, rsa


_OLD_HEADER = b"VP1"
_NEW_HEADER = b"VP2"
_MAX_PRESET_SIZE = 1_000_000
_MLDSA_CONTEXT = b"voice-preset-v2"


def make_legacy_voice_preset_keys() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def make_current_voice_preset_keys() -> tuple[mldsa.MLDSA65PrivateKey, mldsa.MLDSA65PublicKey]:
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def publish_voice_preset(private_key: mldsa.MLDSA65PrivateKey, preset: bytes) -> bytes:
    if not isinstance(preset, bytes) or len(preset) > _MAX_PRESET_SIZE:
        raise ValueError("invalid voice preset")
    message = _NEW_HEADER + struct.pack(">I", len(preset)) + preset
    signature = private_key.sign(message, context=_MLDSA_CONTEXT)
    return message + signature


def publish_voice_preset_v1(private_key: rsa.RSAPrivateKey, preset: bytes) -> bytes:
    if not isinstance(preset, bytes) or len(preset) > _MAX_PRESET_SIZE:
        raise ValueError("invalid voice preset")
    message = _OLD_HEADER + struct.pack(">I", len(preset)) + preset
    signature = private_key.sign(
        message,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )
    return message + signature


def review_voice_preset(
    legacy_public_key: rsa.RSAPublicKey,
    current_public_key: mldsa.MLDSA65PublicKey,
    packet: bytes,
) -> bytes:
    if not isinstance(packet, bytes) or len(packet) < 7:
        raise ValueError("invalid voice preset packet")
    header = packet[:3]
    size = struct.unpack(">I", packet[3:7])[0]
    if size > _MAX_PRESET_SIZE:
        raise ValueError("invalid voice preset size")
    if header == _OLD_HEADER:
        signature_size = (legacy_public_key.key_size + 7) // 8
        message_end = 7 + size
        if len(packet) != message_end + signature_size:
            raise ValueError("invalid legacy voice preset length")
        return packet[7:message_end]
    if header == _NEW_HEADER:
        message_end = 7 + size
        if len(packet) != message_end + 3309:
            raise ValueError("invalid current voice preset length")
        try:
            current_public_key.verify(packet[message_end:], packet[:message_end], context=_MLDSA_CONTEXT)
        except InvalidSignature as error:
            raise ValueError("current voice preset signature is invalid") from error
        return packet[7:message_end]
    raise ValueError("unsupported voice preset version")
