import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_cache():
    store, master = {}, os.urandom(32)
    M.cache_put(store, master, "a", "tile-1", b"png")
    assert M.cache_get(store, master, "a", "tile-1") == b"png"
    assert M.cache_get(store, master, "b", "tile-1") is None
    assert M.tenant_key(master, "a") != M.tenant_key(master, "b")
