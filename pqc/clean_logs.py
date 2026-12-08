"""Cleans coding-agent session files before they are published. Standard library only.

usage: python pqc/clean_logs.py <session files or folders> --out pqc/data/<role>/logs --hide "Name" "handle"

Removes every image, attached document and long encoded blob; replaces keys, tokens, email addresses, home
folder names, the values in .env and each --hide text with a placeholder. It then rescans its own output and
fails if anything it knows about is left. It cannot know what else is private: a person still reads the result.
"""

import argparse
import collections
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
SUFFIXES = {".jsonl", ".json", ".md", ".txt"}
PATTERNS = [
    ("KEY", r"\b(?:hf|ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}"),
    ("KEY", r"\bsk-[A-Za-z0-9_-]{20,}"),
    ("KEY", r"\ba[ks]-[A-Za-z0-9]{20,}"),
    ("KEY", r"\bAKIA[0-9A-Z]{16}\b"),
    ("KEY", r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("KEY", r"(?i)(?<=bearer )[A-Za-z0-9._-]{20,}"),
    ("CODE", r"(?<=one-time code: )[A-Z0-9]{4}-[A-Z0-9]{4}"),
    ("EMAIL", r"\b[A-Za-z0-9._%+-]+@(?!anthropic\.com|users\.noreply|example\.)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
]
# C:\Users\x, /c/Users/x, /home/x, /Users/x and Claude Code's folder form C--Users-x, with any JSON escaping
HOME = re.compile(r"(?i)(?:Users[\\/]+|/home/|C--Users-)(?!<|Public\b|you\b)([A-Za-z0-9._-]*[A-Za-z0-9_])")
GENERIC = {"user", "users", "name", "root", "runner", "username", "PERSON"}
BLOB = re.compile(r"[A-Za-z0-9+/_=-]{500,}")


def find_names(texts):
    """Account folder names that appear in any home path."""
    return {m.group(1) for text in texts for m in HOME.finditer(text)} - GENERIC


def build_rules(hide, secrets):
    rules = [("KEY", re.compile(re.escape(s))) for s in sorted(secrets, key=len, reverse=True)]
    rules += [(label, re.compile(pattern)) for label, pattern in PATTERNS]
    rules += [("PERSON", re.compile(re.escape(h), re.IGNORECASE)) for h in sorted(hide, key=len, reverse=True)]
    return rules


def scrub(text, rules, counts):
    text, found = BLOB.subn("<removed-blob>", text)
    counts["blobs"] += found
    for label, pattern in rules:
        text, found = pattern.subn(f"<{label}>", text)
        counts[label] += found
    return text


def clean(value, rules, counts):
    if isinstance(value, str):
        return scrub(value, rules, counts)
    if isinstance(value, list):
        return [clean(v, rules, counts) for v in value]
    if isinstance(value, dict):
        if value.get("type") in ("image", "document", "input_image", "image_url"):
            counts["images and documents"] += 1
            return {"type": "text", "text": "<image or document removed>"}
        return {scrub(k, rules, counts): clean(v, rules, counts) for k, v in value.items()}
    return value


def clean_text(text, suffix, rules, counts):
    if suffix == ".json":
        return json.dumps(clean(json.loads(text), rules, counts), ensure_ascii=False)
    if suffix != ".jsonl":
        return scrub(text, rules, counts)
    lines = []
    for line in text.splitlines():
        try:
            lines.append(json.dumps(clean(json.loads(line), rules, counts), ensure_ascii=False))
        except json.JSONDecodeError:
            lines.append(scrub(line, rules, counts))
    return "\n".join(lines) + "\n"


def env_values(path=ROOT / ".env"):
    if not path.exists():
        return set()
    values = (line.partition("=")[2].strip().strip("\"'") for line in path.read_text(encoding="utf-8").splitlines())
    return {v for v in values if len(v) >= 8}


def gather(inputs):
    """(source file, path to write it to) for every session file under the inputs."""
    for given in map(pathlib.Path, inputs):
        if given.is_file():
            yield given, pathlib.Path(given.name)
            continue
        if not given.is_dir():
            raise SystemExit(f"no such file or folder: {given}")
        for path in sorted(given.rglob("*")):
            relative = path.relative_to(given)
            if path.is_file() and path.suffix in SUFFIXES and "memory" not in relative.parts:
                yield path, relative


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("inputs", nargs="+")
    parser.add_argument("--out", required=True)
    parser.add_argument("--hide", nargs="*", default=[], help="your names, handles and anything else private")
    args = parser.parse_args()

    files = list(gather(args.inputs))
    if not files:
        raise SystemExit("no session files found")
    texts = {source: source.read_text(encoding="utf-8", errors="replace") for source, _ in files}
    hide = {h for h in [*args.hide, *find_names(texts.values())] if len(h) >= 3}
    rules = build_rules(hide, env_values())
    counts, left = collections.Counter(), collections.Counter()
    for source, relative in files:
        cleaned = clean_text(texts[source], source.suffix, rules, counts)
        target = pathlib.Path(args.out) / scrub(relative.as_posix(), rules, counts).replace("<", "").replace(">", "")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(cleaned, encoding="utf-8", newline="\n")
        clean_text(cleaned, source.suffix, rules, left)  # reads decoded strings, so escapes are no false alarm
    print(f"{len(files)} files written to {args.out}; replaced: {dict(+counts)}")
    if +left:
        raise SystemExit(f"STILL PRESENT, do not publish: {dict(+left)}")
    print("rescan clean. Now read through the result before publishing it.")


if __name__ == "__main__":
    main()
