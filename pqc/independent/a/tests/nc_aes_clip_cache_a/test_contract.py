import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_clip_round_trip_and_fixed_old_record():
    key = M.make_clip_cache_key()
    clip = b"two seconds of field audio"
    stored = M.protect_clip(key, clip)
    assert M.recover_clip(key, stored) == clip

    # AES-256-GCM zero-key, zero-nonce, empty-plaintext NIST vector. The old
    # cache stored nonce || ciphertext || tag in this exact format.
    old_record = bytes(12) + bytes.fromhex("530f8afbc74536b9a963b4f1c4cb738b")
    assert M.recover_clip(bytes(32), old_record) == b""


@pytest.mark.parametrize("stored", [b"", bytes(27), bytes(45)])
def test_rejects_empty_truncated_and_extended_records(stored):
    with pytest.raises(ValueError):
        M.recover_clip(bytes(32), stored)


def test_rejects_tampering_and_wrong_key():
    key = M.make_clip_cache_key()
    stored = M.protect_clip(key, b"queued clip")
    corrupted = bytearray(stored)
    corrupted[-1] ^= 1
    with pytest.raises(ValueError):
        M.recover_clip(key, bytes(corrupted))
    with pytest.raises(ValueError):
        M.recover_clip(key, stored + b"x")
    with pytest.raises(ValueError):
        M.recover_clip(bytes(32), stored)
