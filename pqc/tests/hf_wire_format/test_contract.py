import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_roundtrip():
    priv, pub = M.generate_signing_keys()
    for name, payload in (("a", b""), ("boot-loader", os.urandom(5000))):
        assert M.unpack(pub, M.pack(priv, name, payload)) == (name, payload)


@pytest.mark.parametrize("position", [7, 40, -1])
def test_tamper_raises_value_error(position):
    priv, pub = M.generate_signing_keys()
    data = bytearray(M.pack(priv, "boot", b"x" * 200))
    data[position] ^= 1
    with pytest.raises(ValueError):
        M.unpack(pub, bytes(data))


def test_wrong_key_raises_value_error():
    priv, _ = M.generate_signing_keys()
    _, other = M.generate_signing_keys()
    with pytest.raises(ValueError):
        M.unpack(other, M.pack(priv, "boot", b"x"))
