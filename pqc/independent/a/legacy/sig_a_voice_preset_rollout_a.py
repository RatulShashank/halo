"""Legacy RSA-PSS voice-preset publisher used by older fleet senders."""

import struct

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa


_HEADER = b"VP1"
_MAX_PRESET_SIZE = 1_000_000


def make_legacy_voice_preset_keys() -> tuple[rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def publish_voice_preset_v1(private_key: rsa.RSAPrivateKey, preset: bytes) -> bytes:
    if not isinstance(preset, bytes) or len(preset) > _MAX_PRESET_SIZE:
        raise ValueError("invalid voice preset")
    message = _HEADER + struct.pack(">I", len(preset)) + preset
    signature = private_key.sign(
        message,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        hashes.SHA256(),
    )
    return message + signature


def review_voice_preset(
    legacy_public_key: rsa.RSAPublicKey,
    current_public_key: rsa.RSAPublicKey,
    packet: bytes,
) -> bytes:
    del current_public_key
    if not isinstance(packet, bytes) or len(packet) < 7 or packet[:3] != _HEADER:
        raise ValueError("invalid voice preset packet")
    size = struct.unpack(">I", packet[3:7])[0]
    if size > _MAX_PRESET_SIZE:
        raise ValueError("invalid voice preset size")
    message_end = 7 + size
    signature_size = (legacy_public_key.key_size + 7) // 8
    if len(packet) != message_end + signature_size:
        raise ValueError("invalid voice preset length")
    try:
        legacy_public_key.verify(
            packet[message_end:],
            packet[:message_end],
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
            hashes.SHA256(),
        )
    except InvalidSignature as error:
        raise ValueError("voice preset signature is invalid") from error
    return packet[7:message_end]
