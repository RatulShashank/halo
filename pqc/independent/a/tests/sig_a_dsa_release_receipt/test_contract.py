import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_receipt_authenticates_release_fields():
    private_key, public_key = M.create_publisher_keys()
    release = {"build": "2026.12.08+17", "channel": "stable", "sha256": "a1b2c3"}
    receipt = M.issue_release_receipt(private_key, release)

    assert M.check_release_receipt(public_key, release, receipt) is True
    altered_release = dict(release, sha256="deadbeef")
    assert M.check_release_receipt(public_key, altered_release, receipt) is False

    _, other_public = M.create_publisher_keys()
    assert M.check_release_receipt(other_public, release, receipt) is False


def test_malformed_receipts_are_rejected():
    private_key, public_key = M.create_publisher_keys()
    release = {"build": "2026.12.08+17", "channel": "stable", "sha256": "a1b2c3"}
    receipt = M.issue_release_receipt(private_key, release)

    for malformed in (b"", receipt[:-1], receipt + b"x"):
        assert M.check_release_receipt(public_key, release, malformed) is False
