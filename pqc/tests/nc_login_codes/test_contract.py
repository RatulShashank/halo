import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_codes():
    secret = M.new_secret()
    code = M.current_code(secret, 1_000_000)
    assert M.check_code(secret, code, 1_000_000) is True
    assert M.check_code(M.new_secret(), code, 1_000_000) is False
