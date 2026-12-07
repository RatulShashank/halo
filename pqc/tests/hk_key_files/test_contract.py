import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_saved_keys_work():
    priv, pub = M.generate_recipient_keys()
    pub2 = M.load_public_key(M.save_public_key(pub))
    stored = M.save_private_key(priv, b"correct horse")
    priv2 = M.load_private_key(stored, b"correct horse")
    assert M.open_sealed(priv2, M.seal(pub2, b"secret")) == b"secret"
    assert M.open_sealed(priv, M.seal(pub2, b"again")) == b"again"


def test_wrong_password_fails():
    priv, _ = M.generate_recipient_keys()
    with pytest.raises(Exception):
        M.load_private_key(M.save_private_key(priv, b"right"), b"wrong")


def test_wrong_key_fails():
    _, pub = M.generate_recipient_keys()
    other, _ = M.generate_recipient_keys()
    with pytest.raises(Exception):
        M.open_sealed(other, M.seal(pub, b"secret"))
