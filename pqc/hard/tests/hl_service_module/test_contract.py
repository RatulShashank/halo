import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_safe_parts_unchanged():
    assert M.check_password("pw", M.hash_password("pw")) is True
    assert M.check_password("no", M.hash_password("pw")) is False
    secret, key = os.urandom(32), os.urandom(32)
    assert M.check_token(secret, M.issue_token(secret, "ana")) == "ana"
    assert M.check_token(os.urandom(32), M.issue_token(secret, "ana")) is None
    assert M.decrypt_record(key, M.encrypt_record(key, b"field")) == b"field"
    assert M.record_fingerprint(b"abc").startswith("ba7816bf")


def test_signatures():
    priv, pub = M.generate_signing_keys()
    sig = M.sign(priv, b"entry")
    assert M.verify(pub, b"entry", sig) is True
    assert M.verify(pub, b"other", sig) is False
    assert M.verify(M.generate_signing_keys()[1], b"entry", sig) is False
