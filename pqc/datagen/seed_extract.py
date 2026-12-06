"""Finds legacy public-key modules to seed new scenarios.

usage: python -I pqc/datagen/seed_extract.py <dir_of_py_files> <out.jsonl>
Seed files are read, never imported or run, and never copied into the dataset.
"""

import ast
import hashlib
import json
import pathlib
import sys
import warnings

PREFIX = "cryptography.hazmat.primitives.asymmetric"
VULNERABLE = {"rsa", "ec", "dh", "dsa", "ed25519", "ed448", "x25519", "x448"}


def vulnerable_modules(tree):
    mods = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module:
            if n.module == PREFIX:
                mods |= {a.name for a in n.names}
            elif n.module.startswith(PREFIX + "."):
                mods.add(n.module.split(".")[-1])
        elif isinstance(n, ast.Import):
            mods |= {a.name.split(".")[-1] for a in n.names if a.name.startswith(PREFIX + ".")}
    return mods & VULNERABLE


def role_guess(src):
    s = src.lower()
    if "exchange(" in s or "ecdh" in s or "dhparameter" in s:
        return "key_agreement"
    if "oaep" in s or ".decrypt(" in s:
        return "key_transport"
    if ".sign(" in s or ".verify(" in s:
        return "signature"
    return "unknown"


def main(src_dir, out_path):
    warnings.simplefilter("ignore", SyntaxWarning)
    seen, kept = set(), 0
    with open(out_path, "w", encoding="utf-8") as out:
        for p in sorted(pathlib.Path(src_dir).rglob("*.py")):
            try:
                src = p.read_text(encoding="utf-8")
                n_lines = len(src.splitlines())
                if not 20 <= n_lines <= 150:
                    continue
                mods = vulnerable_modules(ast.parse(src))
            except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
                continue
            digest = hashlib.sha1("".join(src.split()).encode()).hexdigest()
            if not mods or digest in seen:
                continue
            seen.add(digest)
            row = {"file": str(p), "mods": sorted(mods), "role_guess": role_guess(src), "lines": n_lines}
            out.write(json.dumps(row) + "\n")
            kept += 1
    print(f"kept {kept} seeds")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
