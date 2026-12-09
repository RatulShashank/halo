"""Builds the demo page (a static Hugging Face Space) from two score reports on the exam.

usage: python pqc/demo/make_demo.py --base results/<base>.json --trained results/<ours>.json --out pqc/data/lead/demo

Shows, for each kind of module, one the trained model solves and the untrained model does not, and one the trained
model gets wrong. The totals are taken from the reports; nothing is typed in by hand.
"""

import argparse
import html
import json
import pathlib

EXAM = pathlib.Path(__file__).resolve().parents[1] / "exam.jsonl"
KINDS = {"key_transport": "Encrypting for someone", "signature": "Signing", "key_agreement": "Agreeing a key",
         "mixed": "Encrypting and signing", "no_change": "Already safe"}
STYLE = """
:root{--bg:#f7f8fa;--card:#fff;--ink:#18202b;--mute:#5d6879;--line:#dfe3ea;--ok:#137a4b;--bad:#a32d2d}
@media (prefers-color-scheme:dark){:root{--bg:#10141b;--card:#181e28;--ink:#e8ecf3;--mute:#9aa6b8;--line:#2b3443;
--ok:#6fd6a2;--bad:#ff9a9a}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px 16px}
table{border-collapse:collapse;background:var(--card)}td,th{border:1px solid var(--line);padding:6px 12px;text-align:left}
details{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin:10px 0}
.cols{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
pre{overflow:auto;max-height:420px;border:1px solid var(--line);border-radius:8px;padding:10px;font-size:12.5px}
.ok{color:var(--ok)}.bad{color:var(--bad)}.mute{color:var(--mute)}
"""
README = """---
title: Post-quantum migration with gpt-oss-20b
colorFrom: blue
colorTo: green
sdk: static
pinned: false
---

Examples from the exam of a model trained with [Halo](https://github.com/whitecircle/halo) for the White Circle Halo
Competition.
"""


def passed(row):
    return bool(row["strict"].get("ok"))


def load(path):
    return {r["id"]: r for r in json.loads(pathlib.Path(path).read_text(encoding="utf-8"))["rows"]}


def rate(rows, kind=None):
    chosen = [r for r in rows.values() if kind is None or r["role"] == kind]
    return f"{100 * sum(map(passed, chosen)) / len(chosen):.0f}%" if chosen else "-"


def examples(items, base, trained):
    """(title, item id) pairs: per kind, a win over the base model and a miss, where they exist."""
    for kind, title in KINDS.items():
        ids = sorted(i for i in trained if items[i]["role"] == kind and i in base)
        win = next((i for i in ids if passed(trained[i]) and not passed(base[i])), None)
        miss = next((i for i in ids if not passed(trained[i])), None)
        for label, item_id in ((f"{title}: solved", win), (f"{title}: not solved", miss)):
            if item_id:
                yield label, item_id


def column(title, text, row=None):
    verdict = ""
    if row is not None:
        verdict = ('<span class="ok">passes the tests</span>' if passed(row) else
                   f'<span class="bad">fails: {html.escape(str(row["strict"].get("reason", "")))}</span>')
    return f"<div><b>{title}</b> {verdict}<pre>{html.escape(text)}</pre></div>"


def page(items, base, trained):
    table = "".join(f"<tr><td>{title}</td><td>{rate(base, k)}</td><td>{rate(trained, k)}</td></tr>"
                    for k, title in KINDS.items())
    blocks = "".join(
        f"<details><summary>{html.escape(label)} <span class='mute'>({html.escape(i)})</span></summary><div class='cols'>"
        + column("The old module", items[i]["code"]) + column("gpt-oss-20b", base[i]["answer"], base[i])
        + column("Ours", trained[i]["answer"], trained[i]) + "</div></details>"
        for label, i in examples(items, base, trained))
    return (f"<!doctype html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'>"
            f"<title>Post-quantum migration with gpt-oss-20b</title><style>{STYLE}</style><main>"
            "<h1>Moving Python code to post-quantum cryptography</h1>"
            "<p>gpt-oss-20b, trained with Halo, rewrites quantum-vulnerable code and leaves safe code alone.</p>"
            f"<table><tr><th>Kind of module</th><th>gpt-oss-20b</th><th>Ours</th></tr>{table}"
            f"<tr><th>All</th><th>{rate(base)}</th><th>{rate(trained)}</th></tr></table>"
            f"<h2>Examples</h2>{blocks}"
            "<p class='mute'>Passing these tests is not a security guarantee; review any migration before using it.</p>"
            "</main></html>")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--base", required=True)
    parser.add_argument("--trained", required=True)
    parser.add_argument("--items", default=EXAM)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    lines = pathlib.Path(args.items).read_text(encoding="utf-8").splitlines()
    items = {i["id"]: i for i in map(json.loads, lines)}
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page(items, load(args.base), load(args.trained)), encoding="utf-8", newline="\n")
    (out / "README.md").write_text(README, encoding="utf-8", newline="\n")
    print(f"wrote {out / 'index.html'}")


if __name__ == "__main__":
    main()
