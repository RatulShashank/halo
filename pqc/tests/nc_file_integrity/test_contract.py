import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_manifest():
    files = {"a.jpg": os.urandom(100000), "b c.jpg": b"x"}
    manifest = M.build_manifest(files)
    assert M.find_damaged(files, manifest) == []
    assert M.find_damaged({**files, "a.jpg": b"y"}, manifest) == ["a.jpg"]
