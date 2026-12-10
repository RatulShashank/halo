"""Drops one family from the exam and from every saved result that scored it, with no model run.

usage: python pqc/regrade.py --family sig_a_chart_archive            report only
       python pqc/regrade.py --family sig_a_chart_archive --write    rewrite pqc/exam.jsonl, save regraded results

A result row keeps the verdict it earned, so removing a family's rows and summarising again is the same grade the
remaining items would have got. Regraded copies go to results/regraded/; the originals stay as they are.
"""

import argparse
import hashlib
import json
import pathlib

from eval import run_eval

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXAM = ROOT / "pqc" / "exam.jsonl"
RESULTS = ROOT / "results"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", required=True)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()

    lines = EXAM.read_text(encoding="utf-8").splitlines()
    items = [json.loads(line) for line in lines]
    dropped = {item["id"] for item in items if item["family"] == args.family}
    kept = [line for line, item in zip(lines, items) if item["family"] != args.family]
    print(f"exam: {len(lines)} items, {len(dropped)} in {args.family}, {len(kept)} left")

    out_dir = RESULTS / "regraded"
    for path in sorted(RESULTS.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("rows") if isinstance(data, dict) else None
        if not rows or not any(row["id"] in dropped for row in rows):
            continue
        left = [row for row in rows if row["id"] not in dropped]
        summary = run_eval.summarise(left)
        shown = {effort: s["pass_rate"] for effort, s in summary.items()}
        before = {effort: s["pass_rate"] for effort, s in data["summary"].items()} if "summary" in data else {}
        print(f"{path.name}: {before} -> {shown}")
        if args.write:
            out_dir.mkdir(exist_ok=True)
            (out_dir / path.name).write_bytes(
                (json.dumps(data | {"summary": summary, "rows": left}, indent=1) + "\n").encode("utf-8"))
    if args.write:
        EXAM.write_bytes(("\n".join(kept) + "\n").encode("utf-8"))
        print("new exam sha256", hashlib.sha256(EXAM.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
