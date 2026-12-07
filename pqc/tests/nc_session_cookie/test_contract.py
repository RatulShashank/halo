import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_cookie():
    secret = os.urandom(32)
    cookie = M.make_cookie(secret, {"user": 7})
    assert M.read_cookie(secret, cookie) == {"user": 7}
    assert M.read_cookie(os.urandom(32), cookie) is None
    assert M.read_cookie(secret, M.make_cookie(secret, {}, lifetime=-1)) is None
