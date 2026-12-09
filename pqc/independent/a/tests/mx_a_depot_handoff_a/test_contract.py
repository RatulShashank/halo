import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_round_trip_authenticates_the_ciphertext():
    recipient_private, recipient_public = M.make_depot_recipient_keys()
    depot_private, depot_public = M.make_depot_signing_keys()
    note = b"handoff batch 18; pallet count 6"
    packet = M.write_depot_handoff(recipient_public, depot_private, note)
    assert M.read_depot_handoff(recipient_private, depot_public, packet) == note


def test_rejects_wrong_signer_wrong_recipient_and_tampering():
    recipient_private, recipient_public = M.make_depot_recipient_keys()
    other_recipient, _ = M.make_depot_recipient_keys()
    depot_private, depot_public = M.make_depot_signing_keys()
    _, other_depot_public = M.make_depot_signing_keys()
    packet = M.write_depot_handoff(recipient_public, depot_private, b"sealed handoff note")

    with pytest.raises(ValueError):
        M.read_depot_handoff(recipient_private, other_depot_public, packet)
    with pytest.raises(ValueError):
        M.read_depot_handoff(other_recipient, depot_public, packet)
    damaged = bytearray(packet)
    damaged[-1] ^= 1
    with pytest.raises(ValueError):
        M.read_depot_handoff(recipient_private, depot_public, bytes(damaged))


@pytest.mark.parametrize("packet", [b"", b"DHP1", b"DHP1\x00\x00\x00\x10short"])
def test_rejects_empty_and_short_packets(packet):
    recipient_private, _ = M.make_depot_recipient_keys()
    _, depot_public = M.make_depot_signing_keys()
    with pytest.raises(ValueError):
        M.read_depot_handoff(recipient_private, depot_public, packet)


def test_rejects_trailing_data_after_ciphertext():
    recipient_private, recipient_public = M.make_depot_recipient_keys()
    depot_private, depot_public = M.make_depot_signing_keys()
    packet = M.write_depot_handoff(recipient_public, depot_private, b"checked handoff")
    with pytest.raises(ValueError):
        M.read_depot_handoff(recipient_private, depot_public, packet + b"trailer")
