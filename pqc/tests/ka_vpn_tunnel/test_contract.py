import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_agree():
    priv, pub = M.generate_responder_keys()
    key, message = M.establish(pub)
    assert M.accept(priv, message) == key and len(key) >= 16


def test_fresh_keys():
    _, pub = M.generate_responder_keys()
    assert M.establish(pub)[0] != M.establish(pub)[0]


def _never_agrees(priv, message, key):
    try:
        other = M.accept(priv, message)
    except Exception:
        return
    assert other != key


def test_wrong_key_disagrees():
    _, pub = M.generate_responder_keys()
    other, _ = M.generate_responder_keys()
    key, message = M.establish(pub)
    _never_agrees(other, message, key)


def test_tamper_disagrees():
    priv, pub = M.generate_responder_keys()
    key, message = M.establish(pub)
    bad = bytearray(message)
    bad[len(bad) // 2] ^= 1
    _never_agrees(priv, bytes(bad), key)
