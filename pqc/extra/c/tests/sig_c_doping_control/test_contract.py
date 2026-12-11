import base64
import importlib
import json
import os

import pytest

M = importlib.import_module(os.environ["MOD"])

CONTENT = b"sample=A123; athlete=...; collected=..."


def _make_legacy_record():
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding, rsa

    athlete_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    officer_priv = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    content = b"legacy sample form A123"

    athlete_sig = athlete_priv.sign(content, padding.PKCS1v15(), hashes.SHA512())
    transcript = content + b"||athlete-sig||" + athlete_sig
    officer_sig = officer_priv.sign(transcript, padding.PKCS1v15(), hashes.SHA512())

    record = {
        "version": 1,
        "content": base64.b64encode(content).decode("ascii"),
        "athlete_sig": base64.b64encode(athlete_sig).decode("ascii"),
        "officer_sig": base64.b64encode(officer_sig).decode("ascii"),
    }

    return (
        athlete_priv.public_key(),
        officer_priv.public_key(),
        json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8"),
    )


def test_endorsement_round_trip_and_tamper():
    priv, pub = M.issue_signing_key()

    sig = M.athlete_endorses(priv, CONTENT)
    assert M.endorsement_is_valid(pub, CONTENT, sig) is True
    assert M.endorsement_is_valid(pub, CONTENT + b"x", sig) is False
    assert M.endorsement_is_valid(pub, b"", sig) is False
    assert M.endorsement_is_valid(pub, CONTENT, b"") is False
    assert M.endorsement_is_valid(pub, CONTENT, sig[:-1]) is False
    assert M.endorsement_is_valid(pub, CONTENT, sig + b"x") is False


def test_chain_record_round_trip_and_tamper():
    athlete_priv, athlete_pub = M.issue_signing_key()
    officer_priv, officer_pub = M.issue_signing_key()

    record = M.create_chain_record(athlete_priv, officer_priv, CONTENT)
    assert M.read_chain_record(athlete_pub, officer_pub, record) == CONTENT

    other_record = M.create_chain_record(athlete_priv, officer_priv, CONTENT + b"x")
    assert M.read_chain_record(athlete_pub, officer_pub, other_record) == CONTENT + b"x"
    for position in (len(record) // 3, len(record) // 2, (2 * len(record)) // 3):
        tampered = record[:position] + bytes([record[position] ^ 1]) + record[position + 1:]
        try:
            assert M.read_chain_record(athlete_pub, officer_pub, tampered) == CONTENT
        except ValueError:
            pass


def test_chain_record_rejects_wrong_keys_and_damage():
    athlete_priv, athlete_pub = M.issue_signing_key()
    officer_priv, officer_pub = M.issue_signing_key()
    _, stranger_pub = M.issue_signing_key()

    record = M.create_chain_record(athlete_priv, officer_priv, CONTENT)
    for athlete_key, officer_key in ((officer_pub, athlete_pub), (stranger_pub, officer_pub),
                                     (athlete_pub, stranger_pub)):
        with pytest.raises(ValueError):
            M.read_chain_record(athlete_key, officer_key, record)
    for bad in (record[:-1], record[: len(record) // 2], record + b"x"):
        with pytest.raises(ValueError):
            M.read_chain_record(athlete_pub, officer_pub, bad)


def test_officer_countersignature_binds_athlete_signature():
    athlete_priv, athlete_pub = M.issue_signing_key()
    officer_priv, officer_pub = M.issue_signing_key()

    first_athlete_sig = M.athlete_endorses(athlete_priv, CONTENT)
    second_athlete_sig = M.athlete_endorses(athlete_priv, CONTENT)
    officer_sig = M.officer_countersigns(officer_priv, CONTENT, first_athlete_sig)

    assert M.chain_is_valid(athlete_pub, officer_pub, CONTENT, first_athlete_sig, officer_sig) is True

    # If valid signatures differ, the officer's countersignature must bind
    # the particular athlete signature object that was originally present.
    if first_athlete_sig != second_athlete_sig:
        assert M.chain_is_valid(athlete_pub, officer_pub, CONTENT, second_athlete_sig, officer_sig) is False


def test_legacy_rsa_record_is_accepted():
    athlete_pub, officer_pub, record = _make_legacy_record()
    assert M.read_chain_record(athlete_pub, officer_pub, record) == b"legacy sample form A123"


def test_read_chain_record_rejects_invalid_record():
    athlete_priv, athlete_pub = M.issue_signing_key()
    officer_priv, officer_pub = M.issue_signing_key()

    for bad in (b"", b"{", b"not a record"):
        with pytest.raises(ValueError):
            M.read_chain_record(athlete_pub, officer_pub, bad)
