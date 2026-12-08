import importlib
import os

import pytest

M = importlib.import_module(os.environ["MOD"])


def test_every_member_can_open():
    team = [M.new_member_keys() for _ in range(3)]
    packet = M.distribute_runbook([address for _, address in team], "restart the queue, then page Dana")
    for priv, _ in team:
        assert M.open_runbook(priv, packet) == "restart the queue, then page Dana"


def test_outsider_cannot_open():
    team = [M.new_member_keys() for _ in range(2)]
    outsider, _ = M.new_member_keys()
    packet = M.distribute_runbook([address for _, address in team], "secret steps")
    with pytest.raises(Exception):
        M.open_runbook(outsider, packet)
    assert b"secret steps" not in packet


def test_single_member_and_empty_team():
    priv, address = M.new_member_keys()
    assert M.open_runbook(priv, M.distribute_runbook([address], "solo")) == "solo"
    with pytest.raises(ValueError):
        M.distribute_runbook([], "nobody")


def test_damaged_packets_are_refused():
    priv, address = M.new_member_keys()
    packet = M.distribute_runbook([address], "steps")
    flipped = packet[:-1] + bytes([packet[-1] ^ 1])
    for bad in (b"", packet[:-1], packet[:50], flipped, packet + b"x"):
        with pytest.raises(Exception):
            M.open_runbook(priv, bad)
