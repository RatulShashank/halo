"""Gives saved exam answers the new tries of the slip check (eval/lint.py) without answering the whole exam again.

usage: python pqc/retry_slips.py --results results/regraded/full3_exam222.json --checkpoint <HF repo> --out results/X.json
       python pqc/retry_slips.py --results results/regraded/base222_plain.json --out results/Y.json

With --checkpoint the trained model answers on one Modal H100, as in score_modal.py; without it the model named in the
report answers through OpenRouter, as in eval/run_eval.py. Only answers with a slip are asked again and only answers that
were replaced are graded; every other row keeps the verdict it has.
"""

import argparse
import concurrent.futures
import json
import pathlib
import sys
import types

PQC = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(PQC), str(PQC / "eval"), str(PQC / "datagen")]
import check_access  # noqa: E402
import generate  # noqa: E402
import lint  # noqa: E402
import run_eval  # noqa: E402
import score  # noqa: E402

REPLY = ("answer", "finish")


def merge(rows, replies):
    """The rows with their replaced answers, and the ones among them that need a new verdict."""
    merged = [row | reply if "tries" in reply else row for row, reply in zip(rows, replies, strict=True)]
    return merged, [row for row in merged if "tries" in row]


def ask_openrouter(rows, items, context, tries, model=generate.BASE, max_tokens=8192):
    args = types.SimpleNamespace(model=model, context=context, max_tokens=max_tokens)
    key = check_access.load_env()["OPENROUTER_API_KEY"]
    spent = []

    def sample(indices, attempt):
        def one(i):
            row = rows[i]
            return run_eval.ask(args, key, items[row["id"]], row["effort"], row["seed"] + attempt * generate.RETRY_SEED)

        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            replies = dict(zip(indices, pool.map(one, indices)))
        spent.extend(r["cost"] or 0 for r in replies.values())
        failed = [i for i, r in replies.items() if r["answer"] is None]
        print(f"try {attempt}: {len(failed)} requests failed", flush=True)
        return {i: r for i, r in replies.items() if i not in failed}  # a failed request leaves the first answer

    replies = generate.retry_slips([{k: r.get(k) for k in REPLY} for r in rows], sample, tries)
    print(f"OpenRouter: ${sum(spent):.4f}")
    return replies


def ask_modal(rows, items, checkpoint, tries, name):
    import modal
    import score_modal

    system = run_eval.system_prompt([])
    requests = [{"messages": [{"role": "system", "content": system},
                              {"role": "user", "content": run_eval.user_prompt(items[r["id"]])}],
                 "seed": r["seed"], "effort": None} for r in rows]
    first = [{k: r.get(k) for k in REPLY} for r in rows]
    template = generate.TEMPLATE.read_text(encoding="utf-8")
    with modal.enable_output(), score_modal.app.run(detach=True):
        return score_modal.wait_for(score_modal.generate_remote.spawn(
            checkpoint, template, requests, 32, name, generate.TEMPERATURE, tries, first))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", nargs="+", required=True, help="scored reports of one model")
    parser.add_argument("--checkpoint", help="the trained model; omit for an OpenRouter model")
    parser.add_argument("--tries", type=int, default=2)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    reports = [json.loads(pathlib.Path(p).read_text(encoding="utf-8")) for p in args.results]
    contexts = {tuple(r.get("context", [])) for r in reports}
    if len(contexts) != 1:
        raise SystemExit("the reports used different prompts")
    if len({(r["model"], r.get("max_tokens")) for r in reports}) != 1:
        raise SystemExit("the reports come from different models or token limits")
    rows, items = [row for r in reports for row in r["rows"]], score.load_items()
    print(f"{len(rows)} answers, {sum(bool(lint.slip(r['answer'])) for r in rows)} with a slip")
    if args.checkpoint:
        model, server = args.checkpoint, "transformers eager, Halo 1.3.0 image, 1x H100"
        replies = ask_modal(rows, items, args.checkpoint, args.tries, pathlib.Path(args.out).stem)
    else:
        model, server = reports[0]["model"], "OpenRouter"
        context = [PQC / "datagen" / "prompts" / name for name in contexts.pop()]
        replies = ask_openrouter(rows, items, context, args.tries, model, reports[0].get("max_tokens") or 8192)

    before = run_eval.summarise(rows)
    rows, changed = merge(rows, replies)
    score.write_report(args.out, model, server, rows, None)  # keep the answers even if execution fails
    run_eval.score(changed, items, "modal")
    after = run_eval.summarise(rows)
    score.write_report(args.out, model, server, rows, after)
    for effort in after:
        print(f"{effort}: {before[effort]['pass_rate']} -> {after[effort]['pass_rate']}, unscored {after[effort]['unscored']}")
    print(f"{len(changed)} answers replaced, {sum(r['strict']['ok'] is True for r in changed)} of them pass")


if __name__ == "__main__":
    main()
