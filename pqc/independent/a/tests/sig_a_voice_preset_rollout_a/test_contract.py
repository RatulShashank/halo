import base64
import importlib
import os

import pytest
from cryptography.hazmat.primitives import serialization

M = importlib.import_module(os.environ["MOD"])

_LEGACY_PRESET = b"voice:harbor;rate:slow"


def _legacy_keys():
    return M.make_legacy_voice_preset_keys()


def test_reviews_fixed_packet_from_old_sender():
    legacy_public = serialization.load_pem_public_key(_LEGACY_PUBLIC_KEY)
    _, current_public = (
        M.make_current_voice_preset_keys() if hasattr(M, "make_current_voice_preset_keys") else _legacy_keys()
    )
    fixed_packet = base64.b64decode(_LEGACY_PACKET)
    assert M.review_voice_preset(legacy_public, current_public, fixed_packet) == _LEGACY_PRESET


def test_accepts_old_sender_format():
    legacy_private, legacy_public = _legacy_keys()
    payload = b"voice:ridge;rate:clear"
    packet = M.publish_voice_preset_v1(legacy_private, payload)
    assert M.review_voice_preset(legacy_public, legacy_public, packet) == payload


def test_accepts_upgraded_sender_format_when_available():
    if not hasattr(M, "make_current_voice_preset_keys"):
        return
    legacy_private, legacy_public = _legacy_keys()
    current_private, current_public = M.make_current_voice_preset_keys()
    _, wrong_current_public = M.make_current_voice_preset_keys()
    payload = b"voice:ridge;rate:clear"
    packet = M.publish_voice_preset(current_private, payload)
    assert M.review_voice_preset(legacy_public, current_public, packet) == payload
    with pytest.raises(ValueError):
        M.review_voice_preset(legacy_public, wrong_current_public, packet)


def test_rejects_wrong_keys_and_tampered_signatures():
    legacy_private, legacy_public = _legacy_keys()
    wrong_private, wrong_public = _legacy_keys()
    payload = b"voice:plain;rate:steady"
    packet = M.publish_voice_preset_v1(legacy_private, payload)
    corrupted = bytearray(packet)
    corrupted[-1] ^= 1
    with pytest.raises(ValueError):
        M.review_voice_preset(wrong_public, wrong_public, packet)
    with pytest.raises(ValueError):
        M.review_voice_preset(legacy_public, legacy_public, bytes(corrupted))


def test_rejects_empty_shortened_lengthened_and_unknown_packets():
    legacy_private, legacy_public = _legacy_keys()
    packet = M.publish_voice_preset_v1(legacy_private, b"voice:quarry;rate:calm")
    for malformed in (b"", packet[:8], packet[:-1], packet + b"x", b"VP3" + packet[3:]):
        with pytest.raises(ValueError):
            M.review_voice_preset(legacy_public, legacy_public, malformed)
