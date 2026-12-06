import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_valid():
    priv, pub = M.generate_signing_keys()
    assert M.verify(pub, b"m", M.sign(priv, b"m")) is True


def test_wrong_message():
    priv, pub = M.generate_signing_keys()
    assert M.verify(pub, b"n", M.sign(priv, b"m")) is False


def test_wrong_key():
    priv, _ = M.generate_signing_keys()
    _, other = M.generate_signing_keys()
    assert M.verify(other, b"m", M.sign(priv, b"m")) is False


def test_tampered_signature():
    priv, pub = M.generate_signing_keys()
    sig = bytearray(M.sign(priv, b"m"))
    sig[10] ^= 1
    assert M.verify(pub, b"m", bytes(sig)) is False
