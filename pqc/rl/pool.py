"""Builds the RL question pool: training-family modules with their hidden tests, as a Halo dataset.

usage: python pqc/rl/pool.py [--out pqc/data/rl/pool.jsonl]

Only modules from training families (splits.yaml `train`, plus the Raveesh Kumar and Sarthak Jain families under extra/) go in. Never an eval
family, never Sachin Pandey's independent families, and never a module that is, or has the same code as, one of the 60 practice
questions (`seen.jsonl`) we compare models on. Each row is {prompt, answer}: `prompt` is the user turn exactly as the
exam asks it, `answer` is the item as JSON for the environment to grade against (tests included, never shown).
"""

import argparse
import hashlib
import json
import pathlib
import sys

import yaml

PQC = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PQC), str(PQC / "eval")]
import run_eval  # noqa: E402

PRACTICE = PQC / "data" / "built2" / "seen.jsonl"
KEYS = ("id", "family", "role", "roles", "decision", "legacy_data", "contract", "code", "tests")


def digest(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def train_families():
    """Family ids allowed in the pool: the fixed training split and the Raveesh Kumar and Sarthak Jain scenarios."""
    names = set(yaml.safe_load((PQC / "splits.yaml").read_text(encoding="utf-8"))["train"])
    for part in ("b", "c"):
        names |= {p.stem for p in (PQC / "extra" / part / "scenarios").glob("*.yaml")}
    return names


def candidates():
    """Every module with tests we have from the allowed sources: the scenario folders and the teacher-test files."""
    for root in (PQC, PQC / "extra" / "b", PQC / "extra" / "c"):
        yield from run_eval.family_items(root=root)
    for path in sorted((PQC / "data" / "lead").glob("*_legacy*.jsonl")):
        if not path.name.startswith("eval_legacy"):
            yield from (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines())


def build():
    allowed = train_families()
    practice = [json.loads(line) for line in PRACTICE.read_text(encoding="utf-8").splitlines()]
    banned_ids = {r["id"] for r in practice}
    banned_code = {digest(r["code"]) for r in practice}
    rows, seen_ids, seen_code = [], set(), set()
    for item in candidates():
        if item["family"] not in allowed or item["id"] in banned_ids or item["id"] in seen_ids:
            continue
        code = digest(item["code"])
        if code in banned_code or code in seen_code or not item.get("tests"):
            continue
        seen_ids.add(item["id"])
        seen_code.add(code)
        kept = {k: item.get(k) for k in KEYS}
        rows.append({"prompt": run_eval.user_prompt(item), "answer": json.dumps(kept)})
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(PQC / "data" / "rl" / "pool.jsonl"))
    out = pathlib.Path(parser.parse_args().out)
    rows = build()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    kinds = {}
    for r in rows:
        item = json.loads(r["answer"])
        key = (item["decision"], item["role"])
        kinds[key] = kinds.get(key, 0) + 1
    print(f"{len(rows)} questions -> {out}")
    for key, n in sorted(kinds.items()):
        print(f"  {key[0]:10} {key[1]:14} {n}")


if __name__ == "__main__":
    main()
