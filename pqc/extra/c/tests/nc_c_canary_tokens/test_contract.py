import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_roundtrip_valid():
    secret = b"master-secret-for-canary-tokens"
    token = M.mint_canary(secret, "db-01")
    assert M.read_canary(secret, token) == "db-01"


def test_wrong_secret_rejected():
    token = M.mint_canary(b"secret-a", "db-01")
    with pytest.raises(ValueError):
        M.read_canary(b"secret-b", token)


def test_replayed_tag_for_other_id_rejected():
    secret = b"secret-a"
    id_token = M.mint_canary(secret, "db-01")
    other_token = M.mint_canary(secret, "hr-02")

    forged = (
        id_token.split(b".", 1)[0]
        + b"."
        + other_token.split(b".", 1)[1]
    )

    with pytest.raises(ValueError):
        M.read_canary(secret, forged)


def test_malformed_and_tampered_tokens_rejected():
    secret = b"secret-a"
    token = M.mint_canary(secret, "db-01")

    tampered = bytearray(token)
    tampered[-1] ^= 1

    for candidate in (b"", token[:-1], token + b"x", bytes(tampered)):
        with pytest.raises(ValueError):
            M.read_canary(secret, candidate)


def test_empty_canary_id_rejected():
    with pytest.raises(ValueError):
        M.mint_canary(b"secret-a", "")
