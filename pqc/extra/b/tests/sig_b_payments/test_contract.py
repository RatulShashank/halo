import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_approved_payment_is_read_back():
    priv, pub = M.new_treasury_keys()
    data = M.check_payment(pub, M.approve_payment(priv, "ACME GmbH", 125000, "INV-2041"))
    assert data == {"payee": "ACME GmbH", "cents": 125000, "reference": "INV-2041"}


def test_changed_amount_or_payee_is_refused():
    priv, pub = M.new_treasury_keys()
    instruction = M.approve_payment(priv, "ACME GmbH", 125000, "INV-2041")
    for old, new in ((b"125000", b"925000"), (b"ACME", b"EVIL")):
        with pytest.raises(ValueError):
            M.check_payment(pub, instruction.replace(old, new))


def test_wrong_key_and_damaged_instructions_are_refused():
    priv, pub = M.new_treasury_keys()
    other_priv, other_pub = M.new_treasury_keys()
    instruction = M.approve_payment(priv, "ACME GmbH", 500, "INV-1")
    for who, data in ((other_pub, instruction), (pub, b""), (pub, instruction[:1]), (pub, instruction[:-1]),
                      (pub, instruction + b" "), (pub, M.approve_payment(other_priv, "ACME GmbH", 500, "INV-1"))):
        with pytest.raises(ValueError):
            M.check_payment(who, data)

