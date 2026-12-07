"""Turns the PCAMD dataset (figshare 24805440) into idea cards, entirely inside Modal.

usage: modal run pqc/datagen/seeds.py [--shard 1/2]   -> pqc/data/seeds.jsonl and a printed summary

The archive is third-party code: it is read in memory inside the container, parsed, and never
run. Only names and counts come back. It states no license, so no code from it is ever copied.
"""

import ast
import collections
import hashlib
import json
import pathlib

import modal

PQC = pathlib.Path(__file__).resolve().parent.parent
ARTICLE = "https://api.figshare.com/v2/articles/24805440"
ASYMMETRIC = {"rsa", "ec", "dsa", "dh", "ed25519", "x25519", "ed448", "x448"}
OPERATIONS = {"sign", "verify", "encrypt", "decrypt", "exchange", "private_bytes", "public_bytes",
              "load_pem_private_key", "load_pem_public_key", "CertificateBuilder"}

app = modal.App("pqc-seeds")
image = modal.Image.debian_slim(python_version="3.12").add_local_file(
    PQC / "datagen" / "dedup.py", "/pqc/dedup.py")


def describe(code):
    """Facts about a module that uses public-key `cryptography`, or None."""
    try:
        tree = ast.parse(code)
        nodes = list(ast.walk(tree))
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    algorithms = set()
    for node in nodes:
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("cryptography"):
            algorithms |= ASYMMETRIC & ({a.name for a in node.names} | set(node.module.split(".")))
    if not algorithms:
        return None
    used = {n.attr for n in nodes if isinstance(n, ast.Attribute)} | {n.id for n in nodes if isinstance(n, ast.Name)}
    functions = [n.name for n in nodes if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    return {
        "algorithms": sorted(algorithms),
        "operations": sorted(OPERATIONS & used),
        "functions": [name[:40] for name in functions if not name.startswith("__")][:12],
        "classes": [n.name[:40] for n in nodes if isinstance(n, ast.ClassDef)][:6],
        "async": any(isinstance(n, ast.AsyncFunctionDef) for n in nodes),
        "lines": code.count("\n") + 1,
    }


@app.function(image=image, timeout=900, memory=2048, restrict_modal_access=True)
def scan():
    import sys
    import tarfile
    import urllib.request

    sys.path.insert(0, "/pqc")
    import dedup

    with urllib.request.urlopen(ARTICLE, timeout=60) as response:
        listing = json.load(response)["files"][0]
    path, _ = urllib.request.urlretrieve(listing["download_url"], "/tmp/archive.tar.gz")
    with open(path, "rb") as f:
        if hashlib.file_digest(f, "md5").hexdigest() != listing["computed_md5"]:
            raise RuntimeError("download does not match figshare's checksum")

    tally, cards, kept = collections.Counter(), [], []
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            if not (member.isfile() and member.name.endswith(".py")):
                continue
            tally["python files"] += 1
            if member.size > 40_000:
                continue
            code = archive.extractfile(member).read().decode("utf-8", errors="replace")
            card = describe(code)
            if not card:
                continue
            tally["use public-key cryptography"] += 1
            if not 20 <= card["lines"] <= 150:
                continue
            tally["of those, 20 to 150 lines"] += 1
            try:
                shingles = dedup.shingles(code)
            except Exception:  # untrusted input: skip whatever the tokenizer rejects
                continue
            if any(dedup.jaccard(shingles, other) >= 0.6 for other in kept):
                continue
            kept.append(shingles)
            cards.append({"id": hashlib.sha256(code.encode()).hexdigest()[:10], **card})
    tally["distinct, usable"] = len(cards)
    return dict(tally), sorted(cards, key=lambda c: c["id"])


@app.local_entrypoint()
def main(shard: str = "1/1"):
    part, parts = map(int, shard.split("/"))
    tally, cards = scan.remote()
    mine = cards[part - 1::parts]
    out = PQC / "data" / "seeds.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(c) + "\n" for c in mine), encoding="utf-8")

    def count(field):
        return dict(collections.Counter(v for c in cards for v in c[field]).most_common(20))

    print(json.dumps(tally, indent=1))
    print("algorithms:", count("algorithms"))
    print("operations:", count("operations"))
    print("common function names:", count("functions"))
    print("with classes:", sum(bool(c["classes"]) for c in cards), "| async:", sum(c["async"] for c in cards))
    print(f"wrote {len(mine)} cards to {out}")
