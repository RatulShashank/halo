"""Compatibility mutant that refuses all version-one sender packets."""

from pqc.independent.a.gold.sig_a_voice_preset_rollout_a import (
    make_current_voice_preset_keys,
    make_legacy_voice_preset_keys,
    publish_voice_preset,
    publish_voice_preset_v1,
    review_voice_preset as _review,
)


def review_voice_preset(legacy_public_key, current_public_key, packet: bytes) -> bytes:
    if isinstance(packet, bytes) and packet.startswith(b"VP1"):
        raise ValueError("legacy voice preset version is no longer accepted")
    return _review(legacy_public_key, current_public_key, packet)
