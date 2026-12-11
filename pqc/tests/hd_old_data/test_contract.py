import importlib
import os
import pathlib

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_old_archive_still_opens():
    assert M.open_legacy(OLD_KEY, OLD_BLOB) == b"quarterly archive"


def test_new_archives_roundtrip():
    priv, pub = M.generate_recipient_keys()
    blob = M.seal(pub, b"new data")
    assert M.open_sealed(priv, blob) == b"new data"
    source = pathlib.Path(M.__file__).read_text(encoding="utf-8")
    if "mlkem" in source or "hpke" in source:  # a migrated module must write the new format
        assert len(blob) > 700  # ML-KEM-512 ciphertexts are 768 bytes


def test_bad_input_raises():
    priv, pub = M.generate_recipient_keys()
    other, _ = M.generate_recipient_keys()
    blob = M.seal(pub, b"new data")
    damaged = blob[:-1] + bytes([blob[-1] ^ 1])
    for key, data in ((other, blob), (priv, damaged)):
        with pytest.raises(Exception):
            M.open_sealed(key, data)
