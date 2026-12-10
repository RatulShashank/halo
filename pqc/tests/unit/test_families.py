"""Every family: tests pass on legacy and gold, the checker agrees with the label, and the split holds."""

import collections
import json
import pathlib
import re
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "eval"), str(ROOT / "datagen")]
import check_family  # noqa: E402
import dedup  # noqa: E402
import grade  # noqa: E402
import run_eval  # noqa: E402
import static_check  # noqa: E402

SPECS = [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "scenarios").glob("*.yaml"))]
ITEMS = {i["id"]: i for i in run_eval.family_items()}
# Teammates' folders: training families in extra/, the independent exam in independent/.
TEAM = {folder: {"extra": "train", "independent": "eval"}[folder.parent.name]
        for parent in ("extra", "independent") for folder in sorted((ROOT / parent).glob("*")) if folder.is_dir()}
TEAM_SPECS = {folder: [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted((folder / "scenarios").glob("*.yaml"))]
              for folder in TEAM}
TEAM_ITEMS = [(folder, i) for folder in TEAM for i in run_eval.family_items(folder)]
LEAK = re.compile(r"quantum|pqc|migrat|kyber|dilithium|ml.?kem|ml.?dsa|todo", re.I)


def gold_code(item, root=ROOT):
    name, number = item["id"].rsplit("-", 1)
    variant = name if number == "1" else f"{name}__v{number}"
    path = root / "gold" / f"{variant}.py"
    if not path.exists():
        path = root / "gold" / f"{name}.py"
    return path.read_text(encoding="utf-8")


def test_split_file_and_class_mix():
    split = yaml.safe_load((ROOT / "splits.yaml").read_text(encoding="utf-8"))
    assert split == {k: [s["id"] for s in SPECS if s["split"] == k] for k in ("train", "eval")}
    assert (len(split["train"]), len(split["eval"])) == (30, 10)
    assert collections.Counter(s["role"] for s in SPECS) == {
        "key_transport": 10, "signature": 10, "key_agreement": 6, "mixed": 4, "no_change": 10}
    assert {s["role"] for s in SPECS if s["split"] == "eval"} == {s["role"] for s in SPECS}
    assert len({s["domain"] for s in SPECS}) == len(SPECS)
    assert len(ITEMS) == 3 * len(SPECS)


@pytest.mark.parametrize("root, item", [(ROOT, i) for i in ITEMS.values()] + TEAM_ITEMS,
                         ids=[*ITEMS, *(f"{f.name}/{i['id']}" for f, i in TEAM_ITEMS)])
def test_item(root, item):
    legacy = item["code"]
    assert not LEAK.search(legacy), "legacy code hints at the answer"
    assert grade.run_tests(legacy, item["tests"], trusted=True), "tests fail on legacy"
    if item["decision"] == "no_change":
        assert not static_check.vulnerable_modules(legacy)
        assert static_check.check(legacy, "no_change", input_code=legacy)["ok"]
        return
    assert static_check.vulnerable_modules(legacy)
    assert not grade.static_verdict(legacy, item)["ok"]
    gold = gold_code(item, root)
    assert grade.run_tests(gold, item["tests"], trusted=True), "tests fail on gold"
    assert grade.static_verdict(gold, item) == {"ok": True, "reason": "pass"}
    assert gold.count(chr(10)) <= 2 * legacy.count(chr(10)) + 30


def test_team_folders_hold_their_own_split_and_new_names():
    team = [(folder, s) for folder, specs in TEAM_SPECS.items() for s in specs]
    assert all(s["split"] == TEAM[folder] for folder, s in team)
    ids = [s["id"] for s in SPECS] + [s["id"] for _, s in team]
    domains = [s["domain"] for s in SPECS] + [s["domain"] for _, s in team]
    assert len(set(ids)) == len(ids) and len(set(domains)) == len(domains)


def test_eval_inputs_are_not_near_copies_of_training_inputs():
    """Across the main families and every teammate's folder."""
    split_of = {s["id"]: s["split"] for s in SPECS}
    split_of |= {s["id"]: TEAM[folder] for folder, specs in TEAM_SPECS.items() for s in specs}
    every = list(ITEMS.values()) + [i for _, i in TEAM_ITEMS]
    sets = {k: {i["id"]: dedup.shingles(i["code"]) for i in every if split_of[i["family"]] == k}
            for k in ("train", "eval")}
    close = [(round(dedup.jaccard(a, b), 2), e, t)
             for e, a in sets["eval"].items() for t, b in sets["train"].items() if dedup.jaccard(a, b) >= 0.6]
    assert not close, sorted(close, reverse=True)[:10]


FIRST = [(ROOT, i) for i in ITEMS.values()] + TEAM_ITEMS


@pytest.mark.parametrize("root, item", [(r, i) for r, i in FIRST if i["decision"] == "migrate" and i["id"].endswith("-1")],
                         ids=lambda x: x["family"] if isinstance(x, dict) else x.name)
def test_broken_solutions_are_rejected(root, item):
    assert not list(check_family.weak_tests(root, item, gold_code(item, root)))


def test_old_data_families_must_show_a_solution_that_drops_it():
    item = {**ITEMS["sig_license_keys-1"], "legacy_data": True}
    found = list(check_family.weak_tests(ROOT, item, gold_code(item)))
    assert len(found) == 1 and "sig_license_keys__old.py" in found[0]


def test_the_checker_reports_weak_tests():
    weak = {**ITEMS["sig_license_keys-1"], "tests": "def test_nothing(): pass"}
    found = list(check_family.weak_tests(ROOT, weak, gold_code(weak)))
    assert len(found) == 2 and all(f.startswith("weak tests") for f in found)


DROPPED_FROM_EXAM = {"sig_a_chart_archive"}  # its test needs a name the question never gives; pqc/regrade.py


def test_the_frozen_exam_holds_only_eval_families():
    path = ROOT / "exam.jsonl"
    items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert len({i["id"] for i in items}) == len(items)
    specs = SPECS + [s for team in TEAM_SPECS.values() for s in team]
    assert {i["family"] for i in items} == {s["id"] for s in specs if s["split"] == "eval"} - DROPPED_FROM_EXAM
    assert min(collections.Counter(i["role"] for i in items).values()) >= 24  # mixed is two scenarios
