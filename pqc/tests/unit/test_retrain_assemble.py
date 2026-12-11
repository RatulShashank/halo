import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "retrain"), str(ROOT / "datagen")]
import assemble  # noqa: E402


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def item(item_id, family, *path):
    return {"id": item_id, "family": family, "role": "signature", "decision": "migrate",
            "contract": ["f() -> None"], "code": read(*path)}


ITEMS = {i["id"]: i for i in (
    item("hd-1", "hd_old_data", "legacy", "hd_old_data.py"),
    item("hd-2", "hd_old_data", "legacy", "hd_old_data__v2.py"),
    item("mdl-1", "sig_c_mdl", "extra", "c", "legacy", "sig_c_mdl.py"),
    item("mortgage-1", "kt_c_mortgage", "extra", "c", "legacy", "kt_c_mortgage.py"),
)}
FAMILIES = {"hd_old_data", "sig_c_mdl", "kt_c_mortgage"}
EXAM = [read("legacy", "sig_firmware_manifest.py")]
PRACTICE = [read("extra", "b", "legacy", "sig_b_payments.py")]


def answer(item_id, n, similarity=0.3, ok=True):
    code = ITEMS[item_id]["code"] + f"\n# answer {n}\n"
    return {"id": item_id, "ok": ok, "model": "teacher", "gold_similarity": similarity,
            "answer": f"```json\n{{}}\n```\n```python\n{code}```"}


def run(answers, base_size=100, practice=PRACTICE):
    return assemble.select([{}] * base_size, ITEMS, answers, FAMILIES, EXAM, practice, random.Random(0))


def test_caps_copies_duplicates_failures_and_held_out_families():
    answers = ([answer("hd-1", n) for n in range(6)] + [answer("hd-1", 0)]
               + [answer("hd-1", 9, similarity=0.95), answer("hd-1", 10, ok=False)]
               + [answer("hd-2", 0), answer("mdl-1", 0), answer("mortgage-1", 0)])
    new, report = run(answers)
    families = sorted(row["_meta"]["family"] for row in new)
    assert families == ["hd_old_data"] * 5 + ["sig_c_mdl"]  # 4 for hd-1 (capped), 1 for hd-2
    assert report["dropped: copy of the solution shown"] == 1
    assert report["dropped: duplicate answer"] == 1
    assert report["new rows by family"]["kt_c_mortgage"] == 0
    assert "kt_c_mortgage" not in report["families with no rows"]
    assert len({row["id"] for row in new}) == len(new)


def test_near_copy_of_a_practice_module_is_dropped():
    new, report = run([answer("hd-2", 0), answer("mdl-1", 0)], practice=PRACTICE + [ITEMS["hd-2"]["code"]])
    assert [row["_meta"]["family"] for row in new] == ["sig_c_mdl"]
    assert report["families with no rows"] == ["hd_old_data"]


def test_new_rows_stay_within_a_fifth_of_the_file():
    new, report = run([answer("hd-1", n) for n in range(4)] + [answer("mdl-1", 0)], base_size=8)
    assert report["new row limit (20% of the final file)"] == 2
    assert len(new) == 2
    assert sorted(row["_meta"]["family"] for row in new) == ["hd_old_data", "sig_c_mdl"]  # taken in turn
