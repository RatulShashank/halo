"""Hard families: tests pass on every legacy variant and on its gold; the checker rejects legacy."""

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "eval"), str(ROOT / "datagen")]
import grade  # noqa: E402
import run_eval  # noqa: E402

ITEMS = list(run_eval.family_items(ROOT / "hard"))


def test_item_count():
    assert len(ITEMS) == 15


@pytest.mark.parametrize("item", ITEMS, ids=lambda i: i["id"])
def test_hard_item(item):
    name, number = item["id"].rsplit("-", 1)
    variant = name if number == "1" else f"{name}__v{number}"
    gold = ROOT / "hard" / "gold" / f"{variant}.py"
    if not gold.exists():
        gold = ROOT / "hard" / "gold" / f"{name}.py"
    code = gold.read_text(encoding="utf-8")
    assert grade.run_tests(item["code"], item["tests"], trusted=True), "tests fail on legacy"
    assert grade.run_tests(code, item["tests"], trusted=True), "tests fail on gold"
    assert grade.static_verdict(code, item) == {"ok": True, "reason": "pass"}
    assert not grade.static_verdict(item["code"], item)["ok"]
    assert code.count(chr(10)) <= 2 * item["code"].count(chr(10)) + 30
