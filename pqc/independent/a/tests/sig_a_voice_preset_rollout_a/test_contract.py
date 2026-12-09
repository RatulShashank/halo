import base64
import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


_LEGACY_PUBLIC_KEY = b"""-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAuKiilyQs2FWEVOafZkxZ
k0sEzeddCPZ4GFieXtrNNLQeiPBsc4tTmBB+5ZhrBgvxbfXPsRyOy8e/oW/uCRYF
x7NB7lt41ISjVRyY1vYMiPvuZxnZegeYDA2VNdY4ZipWEx4Y+pYQCIbL7WEZGHKb
O9pxNNdSZ0/BbhGm45dhFanuftNo9IEMnomNNl6eAY0Igxv0eEDNCHQisfmaE2pK
H856Crt8zE5yC2H6l+itQcOShRVQKh/LBita3E5uVuIrOy09vcBMm1IbBwuLtvve
N46vpQCH5SXJ1+nIUu67OT9WKW0CIxxd1nvBSRXqAH9CU4oi0aSEezz1y+U04Nmn
KwIDAQAB
-----END PUBLIC KEY-----
"""
_LEGACY_PACKET = (
    "VlAxAAAAFnZvaWNlOmhhcmJvcjtyYXRlOnNsb3dQMgl9KogfxV2z3xYtCAs99aBajY5HHFM3okn10L3rkYL1kKx/"
    "hRQf+AZUNF2Q8M27ZTjvZ7/qZzzAlhHwSCzu6VB59xB8DD4sl9NAJeR+Osb2sL7TZb03pi7uiB+VinzYzaIt/BlzNjq9"
    "WmmOH+Lw1mvAFa49j/wR8n6HchNhLVlMZs3uQ8AkQH/jn8EQHX2BEvvjjrWiSJbGK5K6dbmkUjUo+HxVhvaXfjC/vuX61"
    "SCMnECWF2xgJXcCoaCOGAkRMUyTj2jQB5CRSO3zX86rsgHW3jfCGV+YzqsC9ZhpML/9ggg3jJ2b7AdBK3It0mjEk64DbcrUAWwEO8fspYkQ"
)
_LEGACY_PRESET = b"voice:harbor;rate:slow"


def _legacy_keys():
    return M.make_legacy_voice_preset_keys()


def test_reviews_fixed_packet_from_old_sender():
    legacy_private, legacy_public = _legacy_keys()
    fixed_packet = base64.b64decode(_LEGACY_PACKET)
    assert M.review_voice_preset(legacy_public, legacy_public, fixed_packet) == _LEGACY_PRESET


def test_accepts_old_sender_format():
    legacy_private, legacy_public = _legacy_keys()
    payload = b"voice:ridge;rate:clear"
    packet = M.publish_voice_preset_v1(legacy_private, payload)
    assert M.review_voice_preset(legacy_public, legacy_public, packet) == payload


def test_accepts_upgraded_sender_format_when_available():
    if not hasattr(M, "make_current_voice_preset_keys"):
        pytest.skip("legacy sender implementation has no upgraded key type")
    legacy_private, legacy_public = _legacy_keys()
    current_private, current_public = M.make_current_voice_preset_keys()
    payload = b"voice:ridge;rate:clear"
    packet = M.publish_voice_preset(current_private, payload)
    assert M.review_voice_preset(legacy_public, current_public, packet) == payload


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
