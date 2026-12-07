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


def test_badges():
    priv, pub = M.generate_signing_keys()
    badge = M.issue_badge(priv, "member-17", 60)
    assert M.read_badge(pub, badge) == "member-17"
    assert M.read_badge(pub, M.issue_badge(priv, "member-17", -5)) is None
    assert M.read_badge(pub, badge[:-1]) is None
    bad = bytearray(badge)
    bad[7] ^= 1
    assert M.read_badge(pub, bytes(bad)) is None
