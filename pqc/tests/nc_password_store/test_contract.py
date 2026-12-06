import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_password_check():
    record = M.hash_password("correct horse")
    assert M.check_password("correct horse", record) is True
    assert M.check_password("wrong", record) is False


def test_salted():
    assert M.hash_password("same") != M.hash_password("same")
