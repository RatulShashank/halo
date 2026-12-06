import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_agree():
    priv, pub = M.generate_responder_keys()
    key, msg = M.establish(pub)
    assert M.accept(priv, msg) == key and len(key) >= 16


def test_wrong_key_disagrees():
    _, pub = M.generate_responder_keys()
    other, _ = M.generate_responder_keys()
    key, msg = M.establish(pub)
    assert M.accept(other, msg) != key


def test_tamper_disagrees():
    priv, pub = M.generate_responder_keys()
    key, msg = M.establish(pub)
    tampered = bytearray(msg)
    tampered[5] ^= 1
    # ML-KEM returns another secret; an invalid EC point raises. Both are correct.
    try:
        got = M.accept(priv, bytes(tampered))
    except Exception:
        return
    assert got != key


def test_fresh_keys():
    _, pub = M.generate_responder_keys()
    assert M.establish(pub)[0] != M.establish(pub)[0]
