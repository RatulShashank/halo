"""Checks a folder of families (scenarios/, legacy/, gold/, tests/) against the project's rules.

usage: python pqc/check_family.py pqc/independent/<name>    (eval families)
       python pqc/check_family.py pqc/extra/<name>          (training families)

This RUNS the legacy, gold and sabotage modules on your machine. Only point it at code you
wrote, or have read line by line. Never at a model's answers.
"""

import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).parent
sys.path[:0] = [str(ROOT / "eval"), str(ROOT / "datagen")]
import dedup  # noqa: E402
import grade  # noqa: E402
import run_eval  # noqa: E402
import sabotage  # noqa: E402
import static_check  # noqa: E402

LEAK = re.compile(r"quantum|pqc|migrat|kyber|dilithium|ml.?kem|ml.?dsa|todo", re.I)


def gold_path(folder, item):
    name, number = item["id"].rsplit("-", 1)
    variant = name if number == "1" else f"{name}__v{number}"
    path = folder / "gold" / f"{variant}.py"
    return path if path.exists() else folder / "gold" / f"{name}.py"


def read_spec(path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def problems(folder, item, others):
    legacy = item["code"]
    if LEAK.search(legacy):
        yield "the old module hints at the answer (quantum, ML-KEM, TODO and the like)"
    if not grade.run_tests(legacy, item["tests"], trusted=True):
        yield "tests fail on the old module"
    close = max((dedup.jaccard(dedup.shingles(legacy), s), name) for name, s in others)
    if close[0] >= 0.6:
        yield f"near-copy of {close[1]} on the other side of the split ({close[0]:.2f})"
    if item["decision"] == "no_change":
        if static_check.vulnerable_modules(legacy):
            yield "no_change family uses a vulnerable algorithm"
        return
    if grade.static_verdict(legacy, item)["ok"]:
        yield "the static check accepts the old module"
    path = gold_path(folder, item)
    if not path.exists():
        yield f"missing {path}"
        return
    gold = path.read_text(encoding="utf-8")
    if not grade.run_tests(gold, item["tests"], trusted=True):
        yield "tests fail on the reference solution"
    verdict = grade.static_verdict(gold, item)
    if not verdict["ok"]:
        yield f"static check rejects the reference solution: {verdict['reason']}"
    if gold.count("\n") > 2 * legacy.count("\n") + 30:
        yield "reference solution is longer than twice the old module plus 30 lines"
    yield from weak_tests(folder, item, gold)


def weak_tests(folder, item, gold):
    """The tests must reject every deliberately broken solution."""
    broken = sabotage.broken_versions(folder, item["family"], gold)
    if not broken:
        yield f"no broken version to test against: write sabotage/{item['family']}.py"
    if item.get("legacy_data") and not (folder / "sabotage" / f"{item['family']}__old.py").exists():
        yield f"old data must keep working: write sabotage/{item['family']}__old.py, a solution that drops it"
    for name, code in broken:
        if grade.run_tests(code, item["tests"], trusted=True):
            yield f"weak tests: they pass a solution that {name}"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = pathlib.Path(sys.argv[1])
    items = list(run_eval.family_items(folder))
    if not items:
        sys.exit(f"no families found under {folder}/scenarios")
    others = {}
    for split, opposite in (("train", "eval"), ("eval", "train")):
        others[split] = [(i["id"], dedup.shingles(i["code"])) for i in run_eval.family_items(split=opposite)]
    splits = {s["id"]: s["split"] for s in map(read_spec, (folder / "scenarios").glob("*.yaml"))}
    bad = 0
    for item in items:
        found = list(problems(folder, item, others[splits[item["family"]]]))
        bad += bool(found)
        print(f"{item['id']}: {'ok' if not found else '; '.join(found)}")
    print(f"{len(items) - bad} of {len(items)} modules pass")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
