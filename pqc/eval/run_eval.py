"""Scores a model on migration items. v0: an OpenAI-compatible endpoint (OpenRouter).

usage: python pqc/eval/run_eval.py --model openai/gpt-oss-20b --effort low medium \\
           --execute modal --out results/probe.json

Items come from the scenario families unless --data names a jsonl file of
{id, family, role, decision, contract, code, tests}. Model-written code never runs
on this machine: --execute modal sends it to the sandbox, and --execute local only
works inside a disposable container (PQC_DISPOSABLE=1).
"""

import argparse
import collections
import concurrent.futures
import json
import os
import pathlib
import sys
import time
import urllib.request

import yaml

ROOT = pathlib.Path(__file__).parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "eval"), str(ROOT / "datagen")]
import check_access  # noqa: E402
import grade  # noqa: E402

SYSTEM = (ROOT / "datagen" / "prompts" / "student.txt").read_text(encoding="utf-8").strip()


def family_items(root=ROOT, split=None, hard=False):
    for spec_path in sorted((root / "scenarios").glob("*.yaml")):
        spec = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
        name = spec["id"]
        if (split and spec["split"] != split) or (hard and not spec["hard"]):
            continue
        tests = (root / "tests" / name / "test_contract.py").read_text(encoding="utf-8")
        legacy = [root / "legacy" / f"{name}.py", *sorted((root / "legacy").glob(f"{name}__*.py"))]
        for i, path in enumerate(legacy, 1):
            fixture = path.with_suffix(".fixture")  # data written by this legacy variant
            prefix = fixture.read_text(encoding="utf-8") if fixture.exists() else ""
            yield {"id": f"{name}-{i}", "family": name, "role": spec["role"], "decision": spec["decision"],
                   "domain": spec["domain"],
                   "roles": spec.get("roles"), "legacy_data": spec.get("legacy_data", False),
                   "contract": spec["contract"], "code": path.read_text(encoding="utf-8"),
                   "tests": prefix + tests}


def system_prompt(context):
    """The student prompt, plus any reference files given for an in-context baseline."""
    extra = [pathlib.Path(p).read_text(encoding="utf-8").strip() for p in context]
    return f"{chr(10)}{chr(10)}".join([SYSTEM, *extra])


def user_prompt(item):
    contract = "; ".join(item["contract"])
    return f"Interface contract (keep these functions): {contract}\n```python\n{item['code']}```"


def ask(args, key, item, effort, seed):
    body = {
        "model": args.model,
        "messages": [{"role": "system", "content": system_prompt(args.context)}, {"role": "user", "content": user_prompt(item)}],
        "temperature": 0.7, "top_p": 0.95, "max_tokens": args.max_tokens, "seed": seed,
        "reasoning": {"effort": effort}, "usage": {"include": True},
    }
    request = urllib.request.Request(
        f"{check_access.OPENROUTER}/chat/completions", data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "User-Agent": "pqc-eval"},
    )
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                data = json.load(response)
            choice = data["choices"][0]
            return {"answer": choice["message"]["content"] or "", "finish": choice.get("finish_reason"),
                    "provider": data.get("provider"), "cost": data.get("usage", {}).get("cost", 0.0)}
        except Exception as e:  # network and provider errors are retried, then reported
            error = f"{type(e).__name__}: {getattr(e, 'code', '')}"
            time.sleep(5 * (attempt + 1))
    return {"answer": None, "error": error, "cost": 0.0}


def code_only(answer, item):
    """The code the model wrote, judged without the answer format: static checks, then tests."""
    codes = [b for lang, b in grade.FENCE.findall(answer) if lang == "python"]
    if item["decision"] == "no_change":
        return {"ok": not codes}, None
    if not codes:
        return {"ok": False}, None
    if not grade.static_verdict(codes[-1], item)["ok"]:
        return {"ok": False}, None
    return {"ok": True}, codes[-1]


def execute(mode, pairs):
    pairs = sorted(set(pairs))
    if mode == "modal":
        import modal_runner

        verdicts = modal_runner.run_many(pairs)
    else:
        with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
            verdicts = list(pool.map(lambda pair: grade.run_tests(*pair), pairs))
    return dict(zip(pairs, verdicts))


def score(rows, items, mode):
    """Fills each row with a strict and a code-only verdict."""
    pending = []
    for row in rows:
        item = items[row["id"]]
        if row["answer"] is None:
            row["strict"] = row["lenient"] = {"ok": None, "step": "request", "reason": row["error"]}
            continue
        needed = []
        row["strict"] = grade.grade(row["answer"], item, run=lambda c, t: needed.append((c, t)) or True)
        row["lenient"], code = code_only(row["answer"], item)
        lenient = (code, item["tests"]) if code else None
        strict = needed[0] if needed else None
        pending.append((row, strict, lenient))
    verdicts = execute(mode, [p for _, s, l in pending for p in (s, l) if p])
    for row, strict, lenient in pending:
        if strict and verdicts[strict] is not True:
            row["strict"] = {"ok": verdicts[strict], "step": "execution", "reason": "hidden tests failed"}
        if lenient and verdicts[lenient] is not True:
            row["lenient"] = {"ok": verdicts[lenient]}


def summarise(rows):
    def rate(group, key):
        done = [r for r in group if r[key]["ok"] is not None]
        return round(100 * sum(r[key]["ok"] for r in done) / len(done), 1) if done else None

    out = {}
    for effort in sorted({r["effort"] for r in rows}):
        group = [r for r in rows if r["effort"] == effort]
        by_role = collections.defaultdict(list)
        for r in group:
            by_role[r["role"]].append(r)
        out[effort] = {
            "items": len(group),
            "unscored": sum(r["strict"]["ok"] is None for r in group),
            "pass_rate": rate(group, "strict"),
            "code_only_pass_rate": rate(group, "lenient"),
            "by_role": {k: {"n": len(v), "pass_rate": rate(v, "strict"), "code_only": rate(v, "lenient")}
                        for k, v in sorted(by_role.items())},
            "failed_at": dict(collections.Counter(r["strict"]["step"] for r in group if not r["strict"]["ok"])),
            "truncated": sum(r.get("finish") == "length" for r in group),
        }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--data")
    parser.add_argument("--split", choices=["train", "eval"], help="only families of this split")
    parser.add_argument("--hard", action="store_true", help="only families marked hard")
    parser.add_argument("--context", nargs="*", default=[], help="files appended to the system prompt")
    parser.add_argument("--effort", nargs="+", default=["medium"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--max-tokens", type=int, default=8192)
    parser.add_argument("--execute", choices=["modal", "local"], required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.data:
        with open(args.data, encoding="utf-8") as f:
            items = [json.loads(line) for line in f]
    else:
        items = list(family_items(split=args.split, hard=args.hard))
    items = {i["id"]: i for i in items[: args.limit]}
    key = check_access.load_env()["OPENROUTER_API_KEY"]
    jobs = [(i, e, s) for i in items.values() for e in args.effort for s in args.seeds]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        replies = list(pool.map(lambda job: ask(args, key, *job), jobs))
    rows = [{"id": i["id"], "role": i["role"], "effort": e, "seed": s, **reply}
            for (i, e, s), reply in zip(jobs, replies)]

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    def save(summary):
        report = {"model": args.model, "tier": f"A ({args.execute})", "max_tokens": args.max_tokens,
                  "context": [pathlib.Path(p).name for p in args.context],
                  "cost_usd": round(sum(r["cost"] or 0 for r in rows), 5), "summary": summary, "rows": rows}
        out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        return report

    save(None)  # keep the paid-for answers even if execution fails
    score(rows, items, args.execute)
    report = save(summarise(rows))
    print(json.dumps({k: report[k] for k in ("cost_usd", "summary")}, indent=1))


if __name__ == "__main__":
    main()
