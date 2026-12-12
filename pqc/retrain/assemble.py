"""Run 5: adds verified teacher answers for the targeted scenarios to Run 3's exact training file.

usage: python pqc/retrain/assemble.py --base pqc/data/built2/train_v2.jsonl --legacy L.jsonl ... \
           --answers A.jsonl ... --exam pqc/exam.jsonl --seen pqc/data/built2/seen.jsonl \
           --held-out pqc/data/run5/hard40.jsonl --families hd_old_data sig_b_warranty ... \
           --out pqc/data/run5/train_run5.jsonl

The base rows are copied unchanged; only new rows are added (retrain_plan.md, section 4). Nothing here calls a model
or runs model-written code: answers were graded in the sandbox when they were made.
"""

import argparse
import collections
import json
import pathlib
import random
import sys

PQC = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PQC / "datagen"), str(pathlib.Path(__file__).parent)]
import pipeline  # noqa: E402
import screen  # noqa: E402

HELD_OUT_FAMILIES = {"kt_c_mortgage", "sig_c_doping_control"}  # the practice set's "hard 40"
MAX_ANSWERS_PER_MODULE = 4
MAX_NEW_SHARE = 0.20
MAX_GOLD_SIMILARITY = 0.8
COPY_THRESHOLD = 0.8  # near-copy of a practice module
EXAM_THRESHOLD = 0.6  # stricter for the exam, as pipeline.build does
STOP_POINT_2_ROWS = 120


def gold_similarity(answer, item):
    """The recorded similarity to the solution the teacher was shown, or computed now if the row lacks it."""
    if answer.get("gold_similarity") is not None:
        return answer["gold_similarity"]
    return pipeline.similarity(answer["answer"], pipeline.training_gold(item["family"]))


def select(base_rows, items, answers, families, exam_codes, practice_codes, rng):
    """New training rows and a report. Pure: no files, no model calls."""
    report = collections.Counter()
    wanted = {i: item for i, item in items.items()
              if item["family"] in families and item["family"] not in HELD_OUT_FAMILIES}
    report["modules offered"] = len(wanted)
    passing = collections.defaultdict(list)
    for answer in answers:
        item = wanted.get(answer["id"])
        if item is None or not answer.get("ok"):
            continue
        if pipeline.unsafe(answer["answer"], item):
            report["dropped: unsafe"] += 1
            continue
        code = pipeline.grade.FENCE.findall(answer["answer"])
        code = [body for lang, body in code if lang == "python"]
        if code and screen.logs_secret(code[-1]):
            report["dropped: logs a secret-looking value"] += 1
            continue
        if code and screen.writes_with_old_algorithm(code[-1]):
            report["dropped: creates new data with an old algorithm"] += 1
            continue
        if screen.echoes_hint(answer["answer"]):
            report["dropped: repeats the teacher's instruction"] += 1
            continue
        similarity = gold_similarity(answer, item)
        if similarity is not None and similarity >= MAX_GOLD_SIMILARITY:
            report["dropped: copy of the solution shown"] += 1
            continue
        if any(answer["answer"] == kept["answer"] for kept in passing[answer["id"]]):
            report["dropped: duplicate answer"] += 1
            continue
        passing[answer["id"]].append(answer)

    solved = [wanted[i] for i in sorted(passing)]
    unique = pipeline.drop_near_copies(solved, COPY_THRESHOLD, against=practice_codes)
    unique = pipeline.drop_near_copies(unique, EXAM_THRESHOLD, against=exam_codes)
    report["modules solved"] = len(solved)
    report["modules after near-copy removal"] = len(unique)

    by_family = collections.defaultdict(list)
    for item in unique:
        for n, answer in enumerate(passing[item["id"]][:MAX_ANSWERS_PER_MODULE]):
            by_family[item["family"]].append({"id": f"{item['id']}-r5t{n}", "messages": pipeline.chat(item, answer["answer"]),
                                              "_meta": {"family": item["family"], "role": item["role"],
                                                        "teacher": answer.get("model")}})
    limit = int(len(base_rows) * MAX_NEW_SHARE / (1 - MAX_NEW_SHARE))
    queues = {family: rng.sample(rows, len(rows)) for family, rows in sorted(by_family.items())}
    new = []
    while len(new) < limit and any(queues.values()):
        for family in sorted(queues):
            if queues[family] and len(new) < limit:
                new.append(queues[family].pop())
    report["new rows"] = len(new)
    report["new row limit (20% of the final file)"] = limit
    counts = collections.Counter(row["_meta"]["family"] for row in new)
    return new, {**report, "new rows by family": {f: counts.get(f, 0) for f in sorted(families)},
                 "families with no rows": sorted(f for f in families if f not in HELD_OUT_FAMILIES and not counts[f])}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True)
    parser.add_argument("--legacy", nargs="+", required=True)
    parser.add_argument("--answers", nargs="+", required=True)
    parser.add_argument("--exam", required=True)
    parser.add_argument("--seen", required=True)
    parser.add_argument("--held-out", nargs="*", default=[])
    parser.add_argument("--families", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if HELD_OUT_FAMILIES & set(args.families):
        sys.exit(f"{sorted(HELD_OUT_FAMILIES & set(args.families))} are the practice set and are never trained on")
    rng = random.Random(0)
    base = pipeline.read_rows([args.base])
    items = {row["id"]: row for row in pipeline.read_rows(args.legacy)}
    exam_codes = [row["code"] for row in pipeline.read_rows([args.exam])]
    practice_codes = [row["code"] for row in pipeline.read_rows([args.seen, *args.held_out])]
    if not exam_codes or not practice_codes:
        sys.exit("the exam and the practice set are both needed to remove near-copies of them")

    new, report = select(base, items, pipeline.read_rows(args.answers), set(args.families), exam_codes,
                         practice_codes, rng)
    rows = base + [{k: v for k, v in row.items() if k != "_meta"} for row in new]
    rng.shuffle(rows)
    out = pathlib.Path(args.out)
    out.unlink(missing_ok=True)
    pipeline.append_rows(out, rows)
    meta = out.with_name(out.stem + "_meta.jsonl")
    meta.unlink(missing_ok=True)
    pipeline.append_rows(meta, [{"id": row["id"], **row["_meta"]} for row in new])
    report = {"base rows": len(base), **report, "rows written": len(rows),
              "stop point 2 (at least 120 new rows)": "pass" if len(new) >= STOP_POINT_2_ROWS else "FAIL: stop"}
    print(json.dumps(report, indent=1))
    out.with_name(out.stem + "_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
