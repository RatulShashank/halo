import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_note_reaches_the_right_desk():
    night, day = M.HandoverDesk(), M.HandoverDesk()
    blob = M.HandoverDesk.leave_note(day.address(), "pump 3 is leaking")
    assert day.read_note(blob) == "pump 3 is leaking"
    with pytest.raises(Exception):
        night.read_note(blob)


def test_notes_are_private_and_fresh():
    desk = M.HandoverDesk()
    a = M.HandoverDesk.leave_note(desk.address(), "gate code 4471")
    b = M.HandoverDesk.leave_note(desk.address(), "gate code 4471")
    assert a != b
    assert b"gate code" not in a


def test_damaged_notes_are_refused():
    desk = M.HandoverDesk()
    blob = M.HandoverDesk.leave_note(desk.address(), "all clear")
    flipped = blob[:-1] + bytes([blob[-1] ^ 1])
    for bad in (b"", blob[:-1], blob[:100], flipped, blob + b"x"):
        with pytest.raises(Exception):
            desk.read_note(bad)


def test_bad_address_is_refused():
    desk = M.HandoverDesk()
    for bad in (b"", desk.address()[:-40], desk.address()[:10], b"not an address"):
        with pytest.raises(Exception):
            M.HandoverDesk.leave_note(bad, "hello")
