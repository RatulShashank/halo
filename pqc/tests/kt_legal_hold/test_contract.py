import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_roundtrip():
    priv, pub = M.generate_recipient_keys()
    for message in (b"", b"x", os.urandom(5000)):
        assert M.open_sealed(priv, M.seal(pub, message)) == message


def test_wrong_key_fails():
    _, pub = M.generate_recipient_keys()
    other, _ = M.generate_recipient_keys()
    with pytest.raises(Exception):
        M.open_sealed(other, M.seal(pub, b"secret"))


def test_tamper_fails():
    priv, pub = M.generate_recipient_keys()
    blob = M.seal(pub, b"secret" * 20)
    for position in (len(blob) // 2, len(blob) - 8):
        bad = bytearray(blob)
        bad[position] = ord("A") if bad[position] != ord("A") else ord("B")
        with pytest.raises(Exception):
            M.open_sealed(priv, bytes(bad))


def test_randomized():
    _, pub = M.generate_recipient_keys()
    assert M.seal(pub, b"same") != M.seal(pub, b"same")


def test_old_copy_still_opens():
    assert M.open_legacy(OLD_KEY, OLD_BLOB) == b"quarterly archive"
