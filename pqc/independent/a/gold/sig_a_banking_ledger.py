"""New ledger rows use ML-DSA while archived ECDSA rows remain readable."""

import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ec, mldsa
from cryptography.hazmat.primitives import hashes


_CONTEXT = b"bank transaction ledger v2"


def create_ledger_keys():
    private_key = mldsa.MLDSA65PrivateKey.generate()
    return private_key, private_key.public_key()


def _transaction_bytes(transaction: dict) -> bytes:
    return json.dumps(transaction, sort_keys=True, separators=(",", ":")).encode()


def record_transaction(priv, transaction: dict) -> bytes:
    body = _transaction_bytes(transaction)
    signature = priv.sign(body, context=_CONTEXT)
    return b"v2:" + signature.hex().encode() + b"\n" + body


def load_transaction(current_pub, legacy_pub, record: bytes) -> dict:
    try:
        header, body = record.split(b"\n", 1)
        version, encoded_signature = header.split(b":", 1)
        signature = bytes.fromhex(encoded_signature.decode("ascii"))
        if version == b"v1":
            legacy_pub.verify(signature, body, ec.ECDSA(hashes.SHA256()))
        elif version == b"v2":
            current_pub.verify(signature, body, context=_CONTEXT)
        else:
            raise ValueError("unsupported ledger record")
        transaction = json.loads(body)
    except (InvalidSignature, UnicodeDecodeError, ValueError, TypeError, json.JSONDecodeError) as error:
        raise ValueError("ledger record rejected") from error
    if not isinstance(transaction, dict):
        raise ValueError("ledger record rejected")
    return transaction
