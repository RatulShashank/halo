import importlib
import os
import pytest

M = importlib.import_module(os.environ["MOD"])


def test_roundtrip():
    priv, pub = M.generate_recipient_keys()
    for msg in (b"", b"x", os.urandom(5000)):
        assert M.open_sealed(priv, M.seal(pub, msg)) == msg


def test_wrong_key_fails():
    _, pub = M.generate_recipient_keys()
    other, _ = M.generate_recipient_keys()
    with pytest.raises(Exception):
        M.open_sealed(other, M.seal(pub, b"secret"))


def test_tamper_fails():
    priv, pub = M.generate_recipient_keys()
    blob = bytearray(M.seal(pub, b"secret"))
    blob[-1] ^= 1
    with pytest.raises(Exception):
        M.open_sealed(priv, bytes(blob))


def test_randomized():
    _, pub = M.generate_recipient_keys()
    assert M.seal(pub, b"same") != M.seal(pub, b"same")
