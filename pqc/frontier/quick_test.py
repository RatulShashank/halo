"""The 24-question test any model can take from one markdown file, and its grader.

usage: python pqc/frontier/quick_test.py write
       python pqc/frontier/quick_test.py grade --answers answers.md --model "<name>" --out results/frontier/<name>_quick.json

`write` regenerates FRONTIER_TESTS.md: guide.md followed by the questions. They are the fixed sample of
eval/score.py --sample 24, shuffled and renumbered because an exam id names the kind of module.
`grade` runs the answers in the Modal sandbox (CPU, cents) and never on this machine.
"""

import argparse
import json
import pathlib
import random
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
PQC = HERE.parent
sys.path[:0] = [str(PQC / "eval")]
import run_eval  # noqa: E402
import score  # noqa: E402

COUNT, ORDER_SEED = 24, 20261211
TESTS = HERE / "FRONTIER_TESTS.md"
MARK = re.compile(r"^#{1,6}[ \t]*Q(\d{2})\b.*$", re.M)
SAVED = {"Trained with Halo": ("run3_slipcheck.json", None), "Untrained, no guide": ("base_plain_slipcheck.json", "low"),
         "Untrained, with the guide": ("base_docs_slipcheck.json", "medium")}


def questions():
    """{"Q01": item, ...} in the fixed order."""
    items = list(score.evenly_spaced(score.load_items(score.EXAM), COUNT).values())
    random.Random(ORDER_SEED).shuffle(items)
    return {f"Q{n:02d}": item for n, item in enumerate(items, 1)}


def document():
    guide = (HERE / "guide.md").read_text(encoding="utf-8").replace("[[SYSTEM_PROMPT]]", run_eval.SYSTEM)
    asked = "\n\n".join(f"### {name}\n\n{run_eval.user_prompt(item)}" for name, item in questions().items())
    return f"{guide.rstrip()}\n\n{asked}\n"


def split_answers(text):
    """{"Q01": answer text}; a question answered twice raises, since picking one would be choosing for the model."""
    parts = MARK.split(text)
    names = [f"Q{n}" for n in parts[1::2]]
    if repeated := {n for n in names if names.count(n) > 1}:
        raise SystemExit(f"answered more than once: {sorted(repeated)}")
    return dict(zip(names, (p.strip() + "\n" for p in parts[2::2])))


def build_rows(answers, asked):
    """One row per question; a missing answer is an empty one, which fails."""
    if unknown := set(answers) - set(asked):
        raise SystemExit(f"no such question: {sorted(unknown)}")
    return [{"id": item["id"], "question": name, "role": item["role"], "effort": "quick test", "seed": 0,
             "answer": answers.get(name, ""), "finish": None} for name, item in asked.items()]


def saved_rates(ids):
    """Pass rates of our saved scorings on the same questions, three answers each."""
    out = {}
    for label, (name, effort) in SAVED.items():
        rows = json.loads((PQC.parent / "results" / name).read_text(encoding="utf-8"))["rows"]
        part = [r["strict"]["ok"] is True for r in rows if r["id"] in ids and effort in (None, r["effort"])]
        out[label] = f"{sum(part)} of {len(part)} ({100 * sum(part) / len(part):.1f}%)"
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("write")
    grade = commands.add_parser("grade")
    grade.add_argument("--answers", required=True)
    grade.add_argument("--model", required=True)
    grade.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.command == "write":
        TESTS.write_text(document(), encoding="utf-8", newline="\n")
        print(f"{TESTS}: {COUNT} questions")
        return
    asked = questions()
    rows = build_rows(split_answers(pathlib.Path(args.answers).read_text(encoding="utf-8")), asked)
    print(f"{sum(bool(r['answer']) for r in rows)} of {COUNT} questions answered")
    run_eval.score(rows, {i["id"]: i for i in asked.values()}, "modal")
    summary = run_eval.summarise(rows)
    score.write_report(args.out, args.model, "one conversation, FRONTIER_TESTS.md", rows, summary)
    print(f"{args.model}: {sum(r['strict']['ok'] is True for r in rows)} of {COUNT}; report in {args.out}")
    for label, rate in saved_rates({r["id"] for r in rows}).items():
        print(f"  same questions, {label}: {rate}")


if __name__ == "__main__":
    main()
