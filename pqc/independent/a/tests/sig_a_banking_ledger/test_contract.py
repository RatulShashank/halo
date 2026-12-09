import importlib
import os

import pytest
from cryptography.hazmat.primitives import serialization

M = importlib.import_module(os.environ["MOD"])

_OLD_TRANSACTION = {
    "account": "acct-17",
    "amount_minor": 2500,
    "sequence": 41,
    "transaction_id": "txn-2041",
}


def test_archived_ledger_record_still_loads():
    legacy_public = serialization.load_pem_public_key(_OLD_PUBLIC_KEY_PEM)
    _, current_public = M.create_ledger_keys()

    assert M.load_transaction(current_public, legacy_public, _OLD_RECORD) == _OLD_TRANSACTION
    changed = _OLD_RECORD.replace(b"2500", b"2501")
    with pytest.raises(ValueError):
        M.load_transaction(current_public, legacy_public, changed)


def test_new_records_and_malformed_records():
    private_key, public_key = M.create_ledger_keys()
    transaction = {
        "account": "acct-88",
        "amount_minor": 7399,
        "sequence": 9,
        "transaction_id": "txn-9009",
    }
    record = M.record_transaction(private_key, transaction)
    assert M.load_transaction(public_key, public_key, record) == transaction

    _, other_public = M.create_ledger_keys()
    with pytest.raises(ValueError):
        M.load_transaction(other_public, other_public, record)
    for malformed in (b"", record[:-1], record + b"x"):
        with pytest.raises(ValueError):
            M.load_transaction(public_key, public_key, malformed)
    header, body = record.split(b"\n", 1)
    version, signature_hex = header.split(b":", 1)
    for malformed_signature in (signature_hex[:-2], signature_hex + b"00"):
        malformed = version + b":" + malformed_signature + b"\n" + body
        with pytest.raises(ValueError):
            M.load_transaction(public_key, public_key, malformed)
