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


@pytest.mark.parametrize("spec", SPECS, ids=lambda s: s["id"])
def test_family(spec):
    name = spec["id"]
    legacy = read("legacy", f"{name}.py")
    tests = read("tests", name, "test_contract.py")
    assert grade.run_tests(legacy, tests, trusted=True), "tests fail on legacy"
    if spec["decision"] == "no_change":
        assert not static_check.vulnerable_modules(legacy)
        return
    assert static_check.vulnerable_modules(legacy)
    gold = read("gold", f"{name}.py")
    assert grade.run_tests(gold, tests, trusted=True), "tests fail on gold"
    assert static_check.check(gold, spec["role"]) == {"ok": True, "reason": "pass"}
    assert not static_check.check(legacy, spec["role"])["ok"]
