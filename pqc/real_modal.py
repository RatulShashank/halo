"""Tries run 3 and the untrained model on real code, without hidden tests. Everything third-party stays in Modal.

usage: python pqc/real_modal.py --checkpoint pqc-migration-model/gptoss-20b-pqc-run3-3ep --out pqc/data/real/run3.json

One Modal H100 downloads the PCAMD archive (figshare 24805440, checksum verified), picks files by the hash of their text
(not by how the models do), asks both models, and checks each answer by reading it: the code parses, no name is
undefined or invented, the original functions are kept, no quantum-vulnerable primitive is left, no secret is logged.
Nothing from the archive runs. Only the models' answers and short facts come back, to a folder git ignores.
"""

import argparse
import json
import pathlib

import modal

PQC = pathlib.Path(__file__).resolve().parent
ARTICLE = "https://api.figshare.com/v2/articles/24805440"
VOLUME = "/mnt/halo"
VULNERABLE = {"rsa", "ec", "dh", "dsa", "ed25519", "ed448", "x25519", "x448"}
SAFE = {"ciphers", "hashes", "hmac", "kdf", "fernet", "padding", "constant_time", "keywrap"}

app = modal.App("pqc-real")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": f"{VOLUME}/hf"})
    .add_local_file(PQC / "eval" / "generate.py", "/root/pqc/eval/generate.py")
    .add_local_file(PQC / "eval" / "lint.py", "/root/pqc/eval/lint.py")
    .add_local_file(PQC / "eval" / "grade.py", "/root/pqc/eval/grade.py")
    .add_local_file(PQC / "datagen" / "static_check.py", "/root/pqc/datagen/static_check.py")
    .add_local_file(PQC / "datagen" / "prompts" / "student.txt", "/root/pqc/datagen/prompts/student.txt")
    .add_local_file(PQC / "reference" / "api_names.json", "/root/pqc/reference/api_names.json")
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)


def crypto_imports(tree):
    """Names imported from cryptography.hazmat.primitives, last part only."""
    import ast

    found = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("cryptography"):
            found |= {a.name for a in n.names} | set((n.module or "").split("."))
        elif isinstance(n, ast.Import):
            for a in n.names:
                if a.name.startswith("cryptography"):
                    found |= set(a.name.split("."))
    return found


def contract_of(tree):
    import ast

    out = []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and not n.name.startswith("_"):
            out.append(f"{n.name}({', '.join(a.arg for a in n.args.args)})")
        elif isinstance(n, ast.ClassDef) and not n.name.startswith("_"):
            for m in n.body:
                if isinstance(m, ast.FunctionDef) and (not m.name.startswith("_") or m.name == "__init__"):
                    out.append(f"{n.name}.{m.name}({', '.join(a.arg for a in m.args.args)})")
    return out[:10]


def pick(wanted_vulnerable, wanted_safe):
    import ast
    import hashlib
    import tarfile
    import urllib.request

    with urllib.request.urlopen(ARTICLE, timeout=60) as response:
        listing = json.load(response)["files"][0]
    path, _ = urllib.request.urlretrieve(listing["download_url"], "/tmp/archive.tar.gz")
    with open(path, "rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != listing["computed_md5"]:
            raise RuntimeError("download does not match figshare's checksum")
    vulnerable, safe, names_seen = [], [], set()
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if not (member.isfile() and member.name.endswith(".py")) or member.size > 40_000:
                continue
            code = archive.extractfile(member).read().decode("utf-8", errors="replace")
            lines = code.count("\n") + 1
            if not 20 <= lines <= 150 or "```" in code or "def test_" in code or "import unittest" in code:
                continue
            try:
                tree = ast.parse(code)
            except (SyntaxError, ValueError, RecursionError, MemoryError):
                continue
            used = crypto_imports(tree)
            contract = contract_of(tree)
            if not used or not contract:
                continue
            key = tuple(sorted(contract))
            if key in names_seen:
                continue
            names_seen.add(key)
            row = {"id": hashlib.sha256(code.encode()).hexdigest()[:10], "code": code, "contract": contract,
                   "lines": lines, "algorithms": sorted(used & VULNERABLE)}
            if used & VULNERABLE:
                vulnerable.append(row)
            elif used & SAFE:
                safe.append(row)
    vulnerable.sort(key=lambda r: r["id"])
    safe.sort(key=lambda r: r["id"])
    return ([{**r, "kind": "migrate"} for r in vulnerable[:wanted_vulnerable]]
            + [{**r, "kind": "control"} for r in safe[:wanted_safe]]), len(vulnerable), len(safe)


def check_answer(answer, item):
    import ast
    import sys

    sys.path[:0] = ["/root/pqc/eval", "/root/pqc/datagen"]
    import grade
    import lint
    import static_check

    out = {"format_ok": False, "decision": None, "code_parses": None, "slip": None, "invented_api": None,
           "contract_kept": None, "vulnerable_left": None, "unchanged": None, "secret_logged": None}
    try:
        report, code = grade.parse(answer)
    except ValueError as e:
        out["format_error"] = str(e)[:80]
        return out
    out["format_ok"], out["decision"] = True, report["decision"]
    if code is None:
        out["unchanged"] = None
        return out
    try:
        new = ast.parse(code)
    except (SyntaxError, ValueError):
        out["code_parses"] = False
        return out
    out["code_parses"] = True
    out["slip"] = lint.slip(f"```python\n{code}```")
    out["invented_api"] = static_check.check(code, "signature", allow_classical=True)["reason"].removeprefix(
        "hallucinated: ") if static_check.check(code, "signature", allow_classical=True)["reason"].startswith(
        "hallucinated") else None
    defined = {n.name for n in ast.walk(new) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    wanted = {c.split("(")[0].split(".")[0] for c in item["contract"]}
    out["contract_kept"] = wanted <= defined
    out["vulnerable_left"] = sorted(static_check.vulnerable_modules(code))
    out["secret_logged"] = static_check.logged_secret(code)
    return out


@app.function(image=image, gpu="H100", timeout=3 * 60 * 60, retries=0, volumes={VOLUME: volume},
              secrets=[modal.Secret.from_name("huggingface-secret")])
def run(checkpoint, template, wanted_vulnerable, wanted_safe, tries):
    import gc
    import re
    import sys

    sys.path[:0] = ["/root/pqc/eval"]
    import generate
    import torch

    system = pathlib.Path("/root/pqc/datagen/prompts/student.txt").read_text(encoding="utf-8").strip()
    items, found_vulnerable, found_safe = pick(wanted_vulnerable, wanted_safe)
    requests = [{"messages": [{"role": "system", "content": system},
                              {"role": "user", "content":
                               f"Interface contract (keep these functions): {'; '.join(i['contract'])}\n"
                               f"```python\n{i['code']}```"}],
                 "seed": 0, "effort": "low"} for i in items]
    results = {}
    for name, path, tpl in (("run3", checkpoint, template), ("untrained", generate.BASE, None)):
        replies = generate.generate(path, requests, tpl, 8, 0.7, tries)
        results[name] = replies
        gc.collect()
        torch.cuda.empty_cache()
    rows = []
    for n, item in enumerate(items):
        crypto_lines = [l.strip()[:160] for l in item["code"].splitlines()
                        if re.search(r"(?i)rsa|ecdsa|ec\.|ed25519|x25519|dsa|oaep|pss|padding|dh\.", l)][:8]
        row = {k: item[k] for k in ("id", "kind", "contract", "lines", "algorithms")} | {"crypto_lines": crypto_lines}
        for name in results:
            reply = results[name][n]
            row[name] = {"answer": reply["answer"], "finish": reply["finish"], "tries": reply.get("tries", 1),
                         "checks": check_answer(reply["answer"], item)}
        rows.append(row)
    return {"candidates": {"migrate": found_vulnerable, "control": found_safe}, "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checkpoint", required=True, help="the trained model: a path on the volume or a Hub repo")
    parser.add_argument("--vulnerable", type=int, default=20)
    parser.add_argument("--safe", type=int, default=6)
    parser.add_argument("--tries", type=int, default=2)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()
    template = (PQC.parent / "jinja-templates" / "gpt-oss" / "gpt-oss-multiturn.jinja").read_text(encoding="utf-8")
    with modal.enable_output(), app.run(detach=True):
        call = run.spawn(args.checkpoint, template, args.vulnerable, args.safe, args.tries)
        import time

        while True:
            try:
                result = call.get(timeout=60)
                break
            except (modal.exception.TimeoutError, modal.exception.ConnectionError, TimeoutError, OSError):
                time.sleep(10)
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes((json.dumps(result, indent=1) + "\n").encode("utf-8"))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
