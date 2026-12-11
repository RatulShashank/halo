import importlib
import os
import pathlib

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_old_card_still_reads():
    assert M.read_old_card(OLD_PUB, OLD_CARD) == {"months": 24, "serial": "WM-1001"}


def test_old_card_must_be_authentic():
    damaged = OLD_CARD.replace(b"24", b"99")
    for key, card in ((OLD_PUB, damaged), (OLD_PUB, b""), (OLD_PUB, OLD_CARD[:-1]),
                      (OLD_PUB, OLD_CARD + b"x"), (OTHER_OLD_PUB, OLD_CARD)):
        with pytest.raises(ValueError):
            M.read_old_card(key, card)


def test_new_card_roundtrip():
    priv, pub = M.create_registry_keys()
    card = M.stamp_card(priv, "FR-77", 12)
    assert M.read_card(pub, card) == {"months": 12, "serial": "FR-77"}
    source = pathlib.Path(M.__file__).read_text(encoding="utf-8")
    if "mldsa" in source:  # a migrated module must write the new format
        assert len(card) > 2000  # ML-DSA-44 signatures are 2,420 bytes


def test_new_card_rejects_forgeries():
    priv, pub = M.create_registry_keys()
    other_priv, other_pub = M.create_registry_keys()
    card = M.stamp_card(priv, "FR-77", 12)
    middle = len(card) // 2
    forged = card[:middle] + bytes([card[middle] ^ 1]) + card[middle + 1:]
    for who, data in ((pub, forged), (pub, b""), (pub, card[:-1]), (pub, card + b"x"),
                      (other_pub, card), (pub, M.stamp_card(other_priv, "FR-77", 12))):
        with pytest.raises(ValueError):
            M.read_card(who, data)
