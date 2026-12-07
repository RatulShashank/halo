import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_keys():
    pepper, key = os.urandom(16), M.new_api_key()
    stored = M.store_form(pepper, key)
    assert M.matches(pepper, key, stored) is True
    assert M.matches(pepper, M.new_api_key(), stored) is False
