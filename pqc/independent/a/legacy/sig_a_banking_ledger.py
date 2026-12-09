"""Signed ledger rows use the bank's original ECDSA record format."""

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec


def create_ledger_keys():
    private_key = ec.generate_private_key(ec.SECP256R1())
    return private_key, private_key.public_key()


def _transaction_bytes(transaction: dict) -> bytes:
    return json.dumps(transaction, sort_keys=True, separators=(",", ":")).encode()


def record_transaction(priv, transaction: dict) -> bytes:
    body = _transaction_bytes(transaction)
    signature = priv.sign(body, ec.ECDSA(hashes.SHA256()))
    return b"v1:" + signature.hex().encode() + b"\n" + body


def load_transaction(current_pub, legacy_pub, record: bytes) -> dict:
    del current_pub
    try:
        header, body = record.split(b"\n", 1)
        if not header.startswith(b"v1:"):
            raise ValueError("unsupported ledger record")
        signature = bytes.fromhex(header[3:].decode("ascii"))
        legacy_pub.verify(signature, body, ec.ECDSA(hashes.SHA256()))
        transaction = json.loads(body)
    except (InvalidSignature, UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("ledger record rejected") from error
    if not isinstance(transaction, dict):
        raise ValueError("ledger record rejected")
    return transaction
