"""Every family: tests pass on legacy and gold, and the static checker agrees with the label."""

import pathlib
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "eval"), str(ROOT / "datagen")]
import grade  # noqa: E402
import static_check  # noqa: E402

SPECS = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "scenarios").glob("*.yaml"))]


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def variants(name):
    return [ROOT / "legacy" / f"{name}.py", *sorted((ROOT / "legacy").glob(f"{name}__*.py"))]


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s["id"])
def test_family(spec):
    name = spec["id"]
    tests = read("tests", name, "test_contract.py")
    roles = ["key_transport", "signature"] if spec["role"] == "mixed" else [spec["role"]]
    assert len(variants(name)) == 3
    for path in variants(name):
        legacy = path.read_text(encoding="utf-8")
        assert grade.run_tests(legacy, tests, trusted=True), f"tests fail on {path.name}"
        if spec["decision"] == "no_change":
            assert not static_check.vulnerable_modules(legacy), path.name
            continue
        assert static_check.vulnerable_modules(legacy), path.name
        assert not any(static_check.check(legacy, role)["ok"] for role in roles), path.name
    if spec["decision"] == "migrate":
        gold = read("gold", f"{name}.py")
        assert grade.run_tests(gold, tests, trusted=True), "tests fail on gold"
        for role in roles:
            assert static_check.check(gold, role) == {"ok": True, "reason": "pass"}
