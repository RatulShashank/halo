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


def test_key_files_work():
    priv, pub = M.generate_recipient_keys()
    private_file, public_file = M.export_officer_keys(priv, pub, b"vault pass")
    blob = M.seal(M.load_officer_public(public_file), b"customer secret")
    assert M.open_sealed(M.load_officer_private(private_file, b"vault pass"), blob) == b"customer secret"


def test_wrong_passphrase_fails():
    priv, pub = M.generate_recipient_keys()
    private_file, _ = M.export_officer_keys(priv, pub, b"vault pass")
    with pytest.raises(Exception):
        M.load_officer_private(private_file, b"guess")
