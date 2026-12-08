import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_tenant_default_assertion_round_trips():
    private_key = M.create_signing_key("tenant-default")
    public_key = private_key.public_key()
    token = M.issue_assertion(
        private_key, {"sub": "user-1", "aud": "app-1"}, "tenant-default"
    )
    claims = M.validate_assertion(public_key, token)
    assert claims == {"sub": "user-1", "aud": "app-1"}


def test_wrong_key_and_malformed_assertions_are_rejected():
    private_key = M.create_signing_key("tenant-default")
    public_key = private_key.public_key()
    token = M.issue_assertion(private_key, {"sub": "user-1"}, "tenant-default")

    other_private_key = M.create_signing_key("tenant-default")
    other_public_key = other_private_key.public_key()

    with pytest.raises(ValueError):
        M.validate_assertion(other_public_key, token)

    for bad in (b"", token[:-1], token + b"x"):
        with pytest.raises(ValueError):
            M.validate_assertion(public_key, bad)


def test_configured_algorithm_profiles_round_trip():
    for profile in ("rsa-sha256", "ecdsa-p256", "ed25519"):
        private_key = M.create_signing_key(profile)
        public_key = private_key.public_key()
        token = M.issue_assertion(private_key, {"sub": profile}, profile)
        claims = M.validate_assertion(public_key, token)
        assert claims["sub"] == profile


def test_key_serialization_round_trip():
    private_key = M.create_signing_key("tenant-default")
    encoded = M.export_public_key(private_key.public_key())
    restored_public_key = M.load_public_key(encoded)
    token = M.issue_assertion(
        private_key, {"sub": "serialized"}, "tenant-default"
    )
    claims = M.validate_assertion(restored_public_key, token)
    assert claims["sub"] == "serialized"
