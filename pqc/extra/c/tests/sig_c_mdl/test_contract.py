import importlib
import json
import os

import pytest
from cryptography.hazmat.primitives.asymmetric import ed448

M = importlib.import_module(os.environ["MOD"])

_OLD_PRIVATE_BYTES = bytes(range(57))
_OTHER_OLD_PRIVATE_BYTES = b"\x07" * 57

_OLD_ATTRIBUTES = {
    "given_name": "Hannah",
    "family_name": "Avery",
    "birth_year": 1998,
    "over_18": True,
}


def _old_keypair():
    priv = ed448.Ed448PrivateKey.from_private_bytes(_OLD_PRIVATE_BYTES)
    return priv, priv.public_key()


def _other_old_public():
    priv = ed448.Ed448PrivateKey.from_private_bytes(_OTHER_OLD_PRIVATE_BYTES)
    return priv.public_key()


def _old_presentation():
    body = json.dumps(
        _OLD_ATTRIBUTES, sort_keys=True, separators=(",", ":")
    ).encode()
    priv, pub = _old_keypair()
    signature = priv.sign(body)
    presentation = b"MDL1" + len(signature).to_bytes(2, "big") + signature + body
    return pub, presentation


OLD_PUBLIC, OLD_PRESENTATION = _old_presentation()
OTHER_OLD_PUBLIC = _other_old_public()


def _current_presentation():
    attributes = {"over_18": True, "birth_year": 2001}
    priv, pub = M.generate_license_keypair()
    presentation = M.issue_presentation(priv, attributes)
    return priv, pub, presentation, attributes


def test_round_trip_current_presentation():
    _, pub, presentation, attributes = _current_presentation()
    assert M.check_presentation(pub, presentation) == attributes


def test_tampered_attributes_are_rejected():
    _, pub, presentation, _ = _current_presentation()
    tampered = presentation[:-1] + bytes([presentation[-1] ^ 1])
    with pytest.raises(ValueError):
        M.check_presentation(pub, tampered)


def test_empty_shortened_and_lengthened_signatures_are_rejected():
    _, pub, presentation, _ = _current_presentation()

    signature_length = int.from_bytes(presentation[4:6], "big")
    signature = presentation[6:6 + signature_length]
    body = presentation[6 + signature_length:]

    shortened = (
        presentation[:4]
        + (signature_length - 1).to_bytes(2, "big")
        + signature[:-1]
        + body
    )
    lengthened = (
        presentation[:4]
        + (signature_length + 1).to_bytes(2, "big")
        + signature
        + b"\x00"
        + body
    )

    for bad in (b"", presentation[:10], shortened, lengthened, presentation + b"\x00"):
        with pytest.raises(ValueError):
            M.check_presentation(pub, bad)


def test_wrong_key_rejects_current_presentation():
    _, pub, presentation, _ = _current_presentation()
    _, other_pub = M.generate_license_keypair()
    with pytest.raises(ValueError):
        M.check_presentation(other_pub, presentation)


def test_old_presentation_created_by_legacy_module_is_accepted():
    assert M.check_presentation(OLD_PUBLIC, OLD_PRESENTATION) == _OLD_ATTRIBUTES


def test_wrong_key_rejects_old_presentation():
    with pytest.raises(ValueError):
        M.check_presentation(OTHER_OLD_PUBLIC, OLD_PRESENTATION)


def test_unsupported_or_bad_version_is_rejected():
    _, pub, presentation, _ = _current_presentation()
    bad_version = b"XXXX" + presentation[4:]
    with pytest.raises(ValueError):
        M.check_presentation(pub, bad_version)
