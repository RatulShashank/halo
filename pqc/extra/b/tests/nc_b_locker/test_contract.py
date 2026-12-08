import importlib
import os
import ssl

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_token_roundtrip_and_refusals():
    secret = os.urandom(32)
    token = M.issue_token(secret, "L-12", "P-9001", 2000)
    assert M.redeem_token(secret, token, 1999) == ("L-12", "P-9001")
    for bad_secret, bad_token, now in ((os.urandom(32), token, 1000), (secret, token, 2001),
                                       (secret, token[:-1] + ("1" if token[-1] == "0" else "0"), 1000), (secret, "", 1000),
                                       (secret, token.split(".")[0], 1000)):
        with pytest.raises(ValueError):
            M.redeem_token(bad_secret, bad_token, now)


def test_receipt_roundtrip_and_refusals():
    blob = M.seal_receipt("correct horse", b"parcel 9001 delivered")
    assert M.open_receipt("correct horse", blob) == b"parcel 9001 delivered"
    assert b"delivered" not in blob
    flipped = blob[:-1] + bytes([blob[-1] ^ 1])
    for passphrase, data in (("wrong", blob), ("correct horse", flipped), ("correct horse", blob[:-1]),
                             ("correct horse", b"")):
        with pytest.raises(Exception):
            M.open_receipt(passphrase, data)


def test_upload_context_verifies_servers():
    context = M.upload_context()
    assert isinstance(context, ssl.SSLContext)
    assert context.verify_mode == ssl.CERT_REQUIRED and context.check_hostname
