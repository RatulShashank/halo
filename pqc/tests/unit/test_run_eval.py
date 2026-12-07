import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "eval"), str(ROOT / "datagen")]
import run_eval  # noqa: E402


def test_scoring_separates_format_from_code(monkeypatch):
    items = {i["id"]: i for i in run_eval.family_items()}
    assert len(items) == 120
    item = items["sig_license_keys-1"]
    gold = (ROOT / "gold" / "sig_license_keys.py").read_text(encoding="utf-8")
    report = json.dumps({"decision": "migrate", "findings": [], "notes": ""})
    good = f"```json\n{report}\n```\n```python\n{gold}```\n"
    no_json = f"```python\n{gold}```\n"
    monkeypatch.setattr(run_eval, "execute", lambda mode, pairs: {p: True for p in pairs})
    rows = [{"id": item["id"], "role": item["role"], "effort": "low", "answer": a} for a in (good, no_json)]
    run_eval.score(rows, items, "modal")
    assert [r["strict"]["ok"] for r in rows] == [True, False]
    assert [r["lenient"]["ok"] for r in rows] == [True, True]
    summary = run_eval.summarise(rows)["low"]
    assert (summary["pass_rate"], summary["code_only_pass_rate"]) == (50.0, 100.0)
