"""Scores one model on the exam: one command, one GPU, in the public Halo image. No token, nothing installed.

usage: python pqc/eval/score.py --model openai/gpt-oss-20b --seed 0 --disposable-container
       python pqc/eval/score.py --model <HF repo or folder of the trained model> --seed 0 --disposable-container
       --sample 24 scores a fixed, evenly spaced part of the exam: a quick check, not the reported result

Scoring runs the code the model wrote, so it needs a container you can throw away; the flag says this is one.
Answers and verdicts go to --out (outside the repository by default). The last line is `PQC_SCORE {...}`.
"""

import argparse
import json
import os
import pathlib
import sys
import tempfile

EVAL = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(EVAL)]
sys.path.append(str(EVAL.parent.parent))  # the checkout's halo, where the image has none installed
import generate  # noqa: E402
import profiles  # noqa: E402
import run_eval  # noqa: E402

EXAM = EVAL.parent / "exam.jsonl"


def load_items(data=None):
    """The items of a jsonl file; by default the committed exam, else the eval families."""
    path = pathlib.Path(data) if data else EXAM
    if data or path.exists():
        print(f"items from {path}")
        items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    else:
        print("items from the eval families")
        items = list(run_eval.family_items(split="eval"))
    return {i["id"]: i for i in items}


def evenly_spaced(items, count):
    """`count` items at equal steps through the file's order, the same ones every time."""
    if not 0 < count <= len(items):
        raise ValueError(f"sample must be between 1 and {len(items)}, got {count}")
    ids = list(items)
    return {i: items[i] for i in (ids[n * len(ids) // count] for n in range(count))}


def build_requests(items, seeds, effort, context=()):
    system = run_eval.system_prompt(context)
    jobs = [(i, s) for i in items.values() for s in seeds]
    requests = [{"messages": [{"role": "system", "content": system},
                              {"role": "user", "content": run_eval.user_prompt(i)}],
                 "seed": s, "effort": effort} for i, s in jobs]
    return jobs, requests


def build_rows(jobs, replies, label):
    return [{"id": i["id"], "role": i["role"], "effort": label, "seed": s, **reply}
            for (i, s), reply in zip(jobs, replies)]


def write_report(out, model, server, rows, summary):
    out = pathlib.Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {"model": model, "server": server, "summary": summary, "rows": rows}
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", required=True)
    parser.add_argument("--family", default="gptoss", help="model family (profiles.py); the submitted one is gptoss")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--data", help="jsonl of items; default: pqc/exam.jsonl")
    parser.add_argument("--sample", type=int, help="score only this many items, evenly spaced and always the same")
    parser.add_argument("--effort", default="low", help="released model only")
    parser.add_argument("--batch-size", type=int, default=0, help="0: the family's own default")
    parser.add_argument("--temperature", type=float, default=generate.TEMPERATURE)
    parser.add_argument("--tries", type=int, default=0, help="new tries for an answer with a slip (lint.py)")
    parser.add_argument("--context", nargs="*", default=[], help="files appended to the system prompt")
    parser.add_argument("--out", help="report path; default: a file in the temporary folder")
    parser.add_argument("--disposable-container", action="store_true",
                        help="confirm that model-written code may run here")
    args = parser.parse_args()
    if not args.disposable_container:
        parser.error("scoring runs model-written code: use a throwaway container and pass --disposable-container")
    os.environ["PQC_DISPOSABLE"] = "1"

    profile = profiles.get(args.family)
    trained = args.model != profile.base
    template = generate.TEMPLATE.read_text(encoding="utf-8") if trained and not profile.native else None
    items = load_items(args.data)
    if args.sample is not None:
        items = evenly_spaced(items, args.sample)
    jobs, requests = build_requests(items, [args.seed], args.effort, args.context)
    batch_size = args.batch_size or profile.batch_size
    replies = generate.generate(args.model, requests, template, batch_size, args.temperature, args.tries,
                                profile=profile)
    rows = build_rows(jobs, replies, "trained format" if trained else args.effort)

    name = f"{pathlib.Path(args.model).name}-seed{args.seed}.json"
    out = args.out or pathlib.Path(tempfile.gettempdir()) / "pqc-score" / name
    server = "transformers eager, 1 GPU"
    write_report(out, args.model, server, rows, None)  # keep the answers even if execution fails
    run_eval.score(rows, items, "local")
    summary = run_eval.summarise(rows)
    write_report(out, args.model, server, rows, summary)
    result = next(iter(summary.values()))
    print(f"report: {out}")
    print("PQC_SCORE " + json.dumps({"model": args.model, "seed": args.seed, "items": result["items"],
                                     "unscored": result["unscored"], "pass_rate": result["pass_rate"]}))


if __name__ == "__main__":
    main()
