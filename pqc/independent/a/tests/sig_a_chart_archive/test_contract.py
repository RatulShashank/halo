import importlib
import os

import pytest
from cryptography.hazmat.primitives.asymmetric import ed25519

M = importlib.import_module(os.environ["MOD"])

_ARCHIVED_PUBLIC_KEY = bytes.fromhex(
    "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c"
)
_ARCHIVED_SIGNATURE = bytes.fromhex(
    "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
    "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
)
_ARCHIVED_RECORD = (
    b"ed25519-v1\n" + _ARCHIVED_SIGNATURE.hex().encode("ascii") + b"\nr"
)


def test_fixed_archived_ed25519_record_remains_readable():
    old_public_key = ed25519.Ed25519PublicKey.from_public_bytes(
        _ARCHIVED_PUBLIC_KEY
    )
    assert M.load_correction({"ed25519-v1": old_public_key}, _ARCHIVED_RECORD) == b"r"
    with pytest.raises(ValueError):
        M.load_correction(
            {"ed25519-v1": old_public_key}, _ARCHIVED_RECORD[:-1] + b"x"
        )


def test_current_correction_round_trip_and_bad_signatures():
    private_key, public_key = M.generate_signing_key()
    keys = {"ed25519-v1": public_key, "mldsa65-v2": public_key}
    payload = b"chart=NC-17; edition=2031-04; correction=shoal-depth"
    archived = M.publish_correction(private_key, payload)
    assert M.load_correction(keys, archived) == payload

    _, wrong_key = M.generate_signing_key()
    with pytest.raises(ValueError):
        M.load_correction({"ed25519-v1": wrong_key, "mldsa65-v2": wrong_key}, archived)

    for bad_record in (
        archived.replace(b"shoal-depth", b"safe-depth"),
        archived.split(b"\n", 2)[0] + b"\n\n" + payload,
        archived.split(b"\n", 2)[0]
        + b"\n"
        + archived.split(b"\n", 2)[1][:-1]
        + b"\n"
        + payload,
        archived.split(b"\n", 2)[0]
        + b"\n"
        + archived.split(b"\n", 2)[1]
        + b"00\n"
        + payload,
        archived + b"x",
    ):
        with pytest.raises(ValueError):
            M.load_correction(keys, bad_record)
