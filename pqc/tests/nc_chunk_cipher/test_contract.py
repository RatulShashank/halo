import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_stream():
    key, data = os.urandom(32), os.urandom(20000)
    sealed = M.encrypt_stream(key, data)
    assert M.decrypt_stream(key, sealed) == data
    with pytest.raises(Exception):
        M.decrypt_stream(key, sealed[:-1])
