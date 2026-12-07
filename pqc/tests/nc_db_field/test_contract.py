import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_column():
    key = M.new_column_key()
    stored = M.encrypt_column(key, 3, "ana@example.org")
    assert M.decrypt_column(key, 3, stored) == "ana@example.org"
    with pytest.raises(Exception):
        M.decrypt_column(key, 4, stored)
