import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def _run():
    priv, pub = M.generate_identity_keys()
    state, hello = M.initiator_start(priv)
    return pub, state, hello


def test_both_sides_agree():
    pub, state, hello = _run()
    key, reply = M.responder_accept(pub, hello)
    assert M.initiator_finish(state, reply) == key and len(key) >= 16


@pytest.mark.parametrize("position", [5, -2])
def test_tampered_hello_is_rejected(position):
    pub, _, hello = _run()
    bad = bytearray(hello)
    bad[position] ^= 1
    with pytest.raises(Exception):
        M.responder_accept(pub, bytes(bad))


def test_wrong_identity_is_rejected():
    _, _, hello = _run()
    with pytest.raises(Exception):
        M.responder_accept(M.generate_identity_keys()[1], hello)


def test_tampered_reply_never_agrees():
    pub, state, hello = _run()
    key, reply = M.responder_accept(pub, hello)
    bad = bytearray(reply)
    bad[5] ^= 1
    try:
        other = M.initiator_finish(state, bytes(bad))
    except Exception:
        return
    assert other != key
