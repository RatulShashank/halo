import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_valid():
    priv, pub = M.generate_signing_keys()
    for message in (b"m", b"line one\nline two", os.urandom(3000)):
        assert M.verify(pub, message, M.sign(priv, message)) is True


def test_wrong_message():
    priv, pub = M.generate_signing_keys()
    assert M.verify(pub, b"other", M.sign(priv, b"message")) is False


def test_wrong_key():
    priv, _ = M.generate_signing_keys()
    _, other = M.generate_signing_keys()
    assert M.verify(other, b"message", M.sign(priv, b"message")) is False


def test_tampered_signature():
    priv, pub = M.generate_signing_keys()
    signature = M.sign(priv, b"message")
    for position in (len(signature) // 2, len(signature) - 8):
        bad = bytearray(signature)
        bad[position] = ord("A") if bad[position] != ord("A") else ord("B")
        assert M.verify(pub, b"message", bytes(bad)) is False


def test_release_file():
    priv, pub = M.generate_signing_keys()
    payload = os.urandom(4000)
    release = M.attach(priv, payload)
    assert M.detach(pub, release) == payload
    for position in (10, len(release) - 20):
        bad = bytearray(release)
        bad[position] ^= 1
        with pytest.raises(ValueError):
            M.detach(pub, bytes(bad))
