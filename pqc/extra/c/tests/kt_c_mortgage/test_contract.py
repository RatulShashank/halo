import importlib
import json
import os

import pytest

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

M = importlib.import_module(os.environ["MOD"])

STATEMENTS = {
    "borrower_id": "B-1042",
    "institution_name": "Maple Leaf Credit Union",
    "monthly_income": 5850,
    "average_balance": 12450,
    "transactions": [
        {"date": "2025-01-02", "description": "Payroll deposit", "amount": 2925},
        {"date": "2025-01-05", "description": "Mortgage payment", "amount": -1250},
    ],
}

_LEGACY_MAGIC = b"STMT1"


def _legacy_json_body(statements):
    return json.dumps(statements, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _legacy_keypair():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    private_key_blob = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    public_key_blob = private_key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return private_key_blob, public_key_blob


def _legacy_encrypt_statement_package(public_key_blob, statements):
    """Retired STMT1 sender logic, copied here to create a real legacy sample."""
    public_key = serialization.load_pem_public_key(public_key_blob)

    body = _legacy_json_body(statements)
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(12)

    ciphertext = AESGCM(aes_key).encrypt(nonce, body, None)
    wrapped_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(algorithm=hashes.SHA1()),
            algorithm=hashes.SHA1(),
            label=None,
        ),
    )

    return (
        _LEGACY_MAGIC
        + len(wrapped_key).to_bytes(2, "big")
        + wrapped_key
        + nonce
        + ciphertext
    )


@pytest.fixture(scope="module")
def keypair():
    return M.issue_recipient_key_bytes()


@pytest.fixture(scope="module")
def other_keypair():
    return M.issue_recipient_key_bytes()


@pytest.fixture(scope="module")
def legacy_sample():
    legacy_private_blob, legacy_public_blob = _legacy_keypair()
    legacy_package = _legacy_encrypt_statement_package(legacy_public_blob, STATEMENTS)
    return legacy_private_blob, legacy_public_blob, legacy_package


def test_roundtrip_and_tamper_rejection(keypair):
    private_blob, public_blob = keypair
    package = M.encrypt_statement_package(public_blob, STATEMENTS)

    assert M.decrypt_statement_package(private_blob, package) == STATEMENTS

    for bad in (b"", package[:-1], package + b"x"):
        with pytest.raises(ValueError):
            M.decrypt_statement_package(private_blob, bad)

    altered = bytearray(package)
    altered[-1] ^= 0x01
    with pytest.raises(ValueError):
        M.decrypt_statement_package(private_blob, bytes(altered))


def test_wrong_private_key_rejected(keypair, other_keypair):
    _, public_blob = keypair
    other_private_blob, _ = other_keypair

    package = M.encrypt_statement_package(public_blob, STATEMENTS)

    with pytest.raises(ValueError):
        M.decrypt_statement_package(other_private_blob, package)


def test_legacy_statement_sample_is_accepted(legacy_sample):
    legacy_private_blob, _, legacy_package = legacy_sample
    assert M.decrypt_statement_package(legacy_private_blob, legacy_package) == STATEMENTS


def test_legacy_statement_tampering_rejected(legacy_sample):
    legacy_private_blob, _, legacy_package = legacy_sample

    for bad in (b"", legacy_package[:-1], legacy_package + b"x"):
        with pytest.raises(ValueError):
            M.decrypt_statement_package(legacy_private_blob, bad)

    altered = bytearray(legacy_package)
    altered[-1] ^= 0x01
    with pytest.raises(ValueError):
        M.decrypt_statement_package(legacy_private_blob, bytes(altered))


def test_legacy_public_key_roundtrip(legacy_sample):
    legacy_private_blob, legacy_public_blob, _ = legacy_sample

    package = M.encrypt_statement_package(legacy_public_blob, STATEMENTS)
    assert M.decrypt_statement_package(legacy_private_blob, package) == STATEMENTS
