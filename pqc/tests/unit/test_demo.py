"""The demo page: totals and examples come from the reports, and model text cannot become page markup."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[2] / "demo"))
import make_demo  # noqa: E402


def row(item_id, ok, answer="a"):
    return {"id": item_id, "role": "signature", "answer": answer, "strict": {"ok": ok, "reason": "tests"}}


def test_page_shows_a_win_and_a_miss_with_real_totals():
    items = {i: {"role": "signature", "code": "old"} for i in ("one", "two")}
    base = {"one": row("one", False), "two": row("two", False)}
    trained = {"one": row("one", True, "<script>x</script>"), "two": row("two", False)}
    assert [i for _, i in make_demo.examples(items, base, trained)] == ["one", "two"]
    text = make_demo.page(items, base, trained)
    assert "<th>0%</th><th>50%</th>" in text and "<script>" not in text and "&lt;script&gt;" in text
