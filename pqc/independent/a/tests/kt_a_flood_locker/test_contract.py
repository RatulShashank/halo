import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_store_and_retrieve_bundle():
    locker = M.SnapshotLocker.generate()
    payload = b"site=North-4\nfirmware=9.2\ncalibration=2031-06-02\n" + b"x" * 512
    bundle = locker.store_bundle(payload)
    assert locker.retrieve_bundle(bundle) == payload


def test_bundle_rejects_wrong_key_and_malformed_data():
    locker = M.SnapshotLocker.generate()
    other_locker = M.SnapshotLocker.generate()
    bundle = locker.store_bundle(b"replace pressure sensor")

    with pytest.raises(ValueError):
        other_locker.retrieve_bundle(bundle)
    for malformed in (b"", bundle[:-1], bundle + b"x", b"BAD!" + bundle[4:]):
        with pytest.raises(ValueError):
            locker.retrieve_bundle(malformed)

    changed = bytearray(bundle)
    changed[-1] ^= 1
    with pytest.raises(ValueError):
        locker.retrieve_bundle(bytes(changed))
