"""Makes training and eval data from the families.

  legacy  a model writes new old-style modules for each family; kept only if the family's tests pass
  teach   a teacher model, given the reference card, migrates each module; kept only if it passes grading
          (--show-gold, --retries: optional help for hard training scenarios; see make_answers)
  build   dedup, balance and write train.jsonl, dpo.jsonl, eval.jsonl (unseen families)
          and seen.jsonl (training families, held back to measure overfitting)

Model-written code runs only in the Modal sandbox. Every command appends to its
output and skips what is already there, so a rerun continues where it stopped.

usage: python pqc/datagen/pipeline.py legacy --split train --provider nebius --model M --per-family 5 \\
           --shard 1/2 --out pqc/data/legacy_<you>.jsonl
       python pqc/datagen/pipeline.py teach --legacy pqc/data/legacy_<you>.jsonl --provider nebius \\
           --model M --samples 3 --out pqc/data/answers_<you>.jsonl
       python pqc/datagen/pipeline.py build --legacy L.jsonl ... --answers A.jsonl ... \\
           --eval-legacy E.jsonl ... --out pqc/data
"""

import argparse
import ast
import collections
import concurrent.futures
import json
import math
import pathlib
import random
import re
import sys
import time
import urllib.request

import yaml

PQC = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PQC), str(PQC / "eval"), str(PQC / "datagen")]
import check_access  # noqa: E402
import check_family  # noqa: E402
import dedup  # noqa: E402
import grade  # noqa: E402
import run_eval  # noqa: E402
import static_check  # noqa: E402

PROVIDERS = {"openrouter": (check_access.OPENROUTER, "OPENROUTER_API_KEY"),
             "nebius": (check_access.NEBIUS, "NEBIUS_API_KEY")}
PROMPTS = PQC / "datagen" / "prompts"
KEY_TRANSPORT = ["RSA-2048 OAEP wrapping an AES-GCM key", "RSA-3072 PKCS1v15 wrapping an AES-GCM key",
                 "RSA-4096 OAEP wrapping a ChaCha20-Poly1305 key", "ephemeral X25519, HKDF and AES-GCM",
                 "ephemeral ECDH on P-256, HKDF and AES-GCM", "ephemeral ECDH on secp256k1, HKDF and AES-GCM"]
SIGNATURE = ["RSA-2048 PSS", "RSA-3072 PKCS1v15 with SHA-256", "ECDSA on P-256", "ECDSA on P-384",
             "ECDSA on secp256k1", "Ed25519", "Ed448", "DSA-2048"]
GROUP_SLOT = "MODP_2048_PRIME_HEX"  # models mistype the prime, so they write this and it is filled in


def modp_2048():
    """The 2048-bit MODP prime of RFC 3526 (group 14), from its defining formula: 2^2048 - 2^1984 - 1 +
    2^64 * (floor(2^1918 pi) + 124476)."""
    def arctan_inverse(x, one):
        term = total = one // x
        n, sign = 1, 1
        while term:
            term //= x * x
            n, sign = n + 2, -sign
            total += sign * (term // n)
        return total

    one = 1 << (1918 + 64)  # guard bits for the truncated series
    pi = 16 * arctan_inverse(5, one) - 4 * arctan_inverse(239, one)
    return 2**2048 - 2**1984 - 1 + 2**64 * ((pi >> 64) + 124476)


GROUP_HEX = f"{modp_2048():X}"
KEY_AGREEMENT = ["X25519", "X448", "ECDH on P-256", "ECDH on P-384", "ECDH on P-521",
                 "classic Diffie-Hellman (the dh module) with the fixed 2048-bit MODP group of RFC 3526"]
STYLES = {
    "layout": ["plain functions", "a class that the required functions use"],
    "type hints": ["with type hints", "without type hints"],
    "docstrings": ["no docstrings", "short docstrings", "long docstrings"],
    "logging": ["no logging", "some logging"],
    "data encoding": ["raw bytes", "length-prefixed fields", "base64 inside JSON", "a dataclass envelope"],
    "configuration": ["module constants", "a frozen dataclass of settings", "environment variables with defaults"],
    "extra helpers": ["no unrelated helpers", "one unrelated helper", "two unrelated helpers"],
    "length": ["about 40 lines", "about 70 lines", "about 110 lines"],
}
RATIOS = {"key_transport": 0.25, "signature": 0.25, "key_agreement": 0.15, "mixed": 0.10, "no_change": 0.25}
BATCH = 40
KEPT_SHARE = 0.7  # generated modules that pass and survive dedup; the pilot kept 158 of 210 before dedup


def read_rows(paths):
    rows = []
    for path in map(pathlib.Path, paths):
        if path.exists():
            rows += [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return rows


def append_rows(path, rows):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(row) + "\n" for row in rows)


def families(split):
    """{family id: [reference items]}: the main tree plus the folders teammates write."""
    extra = "extra" if split == "train" else "independent"
    items = list(run_eval.family_items(split=split))
    for folder in sorted((PQC / extra).glob("*")):
        items += run_eval.family_items(folder, split=split)
    found = collections.defaultdict(list)
    for item in items:
        found[item["family"]].append(item)
    return dict(found)


def algorithms(role, rng):
    if role == "key_transport":
        return rng.choice(KEY_TRANSPORT)
    if role == "signature":
        return rng.choice(SIGNATURE)
    if role == "key_agreement":
        return rng.choice(KEY_AGREEMENT)
    if role == "mixed":
        return f"{rng.choice(KEY_TRANSPORT[:2] + KEY_TRANSPORT[3:5])}, and {rng.choice(SIGNATURE)} signatures"
    return ("only symmetric ciphers, MACs, hashes, key derivation or the ssl module, in the same way as the "
            "reference module; no public-key cryptography")


def legacy_prompt(refs, rng):
    """The prompt for one new module, with the reference module it must behave like."""
    ref = rng.choice(refs)
    algorithm = algorithms(ref["role"], rng)
    style = "; ".join(rng.choice(values) for values in STYLES.values())
    template = (PROMPTS / "legacy.txt").read_text(encoding="utf-8")
    prompt = template.format(domain=ref["domain"], contract="; ".join(ref["contract"]),
                             legacy_variant=algorithm, style_values=style)
    prompt += ("\nHere is one existing implementation. Behave the same way (same errors, same return values), "
               "but write it differently: your own structure and names.\n"
               f"```python\n{ref['code']}```")
    if "Diffie-Hellman" in algorithm:
        prompt += (f'\nDo not type the prime. Write exactly int("{GROUP_SLOT}", 16) for it, with generator 2; the '
                   "digits are filled in afterwards. Do not generate parameters.")
    if ref["legacy_data"]:
        prompt += ("\nData written by the existing implementation must stay readable: keep its algorithms and "
                   "its byte format exactly, whatever the algorithm line above says.")
    return ref, algorithm, style, prompt


def defined_names(code):
    return {n.name for n in ast.parse(code).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def rejection(code, item):
    """Why a generated module is unusable before running it, or None."""
    try:
        names = defined_names(code)
        vulnerable = static_check.vulnerable_modules(code)
    except (SyntaxError, ValueError):
        return "does not parse"
    wanted = {re.match(r"\w+", c).group() for c in item["contract"]}
    if missing := wanted - names:
        return f"missing {sorted(missing)}"
    if check_family.LEAK.search(code):
        return "hints at the answer"
    if bool(vulnerable) == (item["decision"] == "no_change"):
        return "wrong kind of cryptography"
    if "dh" in vulnerable and GROUP_HEX not in code:
        return "Diffie-Hellman without the standard group"
    return None


class Client:
    def __init__(self, provider, model, max_usd=None, max_mtokens=None):
        self.base, name = PROVIDERS[provider]
        self.key = check_access.load_env()[name]
        self.model, self.max_usd, self.max_mtokens = model, max_usd, max_mtokens
        self.cost, self.tokens = 0.0, 0

    def ask(self, messages, temperature, seed):
        body = {"model": self.model, "messages": messages, "temperature": temperature, "top_p": 0.95,
                "max_tokens": 8192, "seed": seed}
        if self.base == check_access.OPENROUTER:
            body["usage"] = {"include": True}
        request = urllib.request.Request(
            f"{self.base}/chat/completions", data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
                     "User-Agent": "pqc-datagen"},
        )
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=300) as response:
                    data = json.load(response)
                usage = data.get("usage") or {}
                self.cost += usage.get("cost") or 0.0
                self.tokens += usage.get("total_tokens") or 0
                return data["choices"][0]["message"]["content"] or ""
            except Exception as e:  # network and provider errors are retried, then skipped
                print(f"request failed: {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr)
                time.sleep(5 * (attempt + 1))
        return None

    def over_budget(self):
        """Dollars only where the provider reports them (OpenRouter); tokens work everywhere."""
        return ((self.max_usd is not None and self.cost >= self.max_usd)
                or (self.max_mtokens is not None and self.tokens >= self.max_mtokens * 1e6))

    def spent(self):
        return f"{self.tokens} tokens, ${self.cost:.4f} reported (Nebius reports tokens only)"


def sandbox(pairs):
    return run_eval.execute("modal", pairs)


def sandbox_logged(pairs):
    """{pair: (passed, pytest output) or None}, run in the Modal sandbox."""
    import modal_runner

    pairs = sorted(set(pairs))
    return dict(zip(pairs, modal_runner.run_many_logged(pairs)))


def batches(jobs, client, work):
    """Run `work` over jobs in batches, stopping at the budget, so paid answers are saved as they come."""
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for start in range(0, len(jobs), BATCH):
            if client.over_budget():
                print(f"stopped at the budget: {client.spent()}")
                return
            chunk = jobs[start:start + BATCH]
            yield list(zip(chunk, pool.map(work, chunk)))


def distinct_by_family(items):
    """family -> "distinct/total" modules; a trailing "!" marks more than 30% near-copies."""
    groups = collections.defaultdict(list)
    for item in items:
        groups[item["family"]].append(item)
    report = {}
    for family, group in sorted(groups.items()):
        distinct = len(drop_near_copies(group, 0.8))
        report[family] = f"{distinct}/{len(group)}" + (" !" if distinct < 0.7 * len(group) else "")
    return report


def modules_per_family(found, args):
    """Modules to ask for in each family. With a total, each role gets its share of the balanced dataset, so a role
    with few families is not what limits it. Counted over all families, so both shards agree."""
    if args.per_family:
        return dict.fromkeys(found, args.per_family)
    roles = {name: items[0]["role"] for name, items in found.items()}
    families_of = collections.Counter(roles.values())
    return {name: math.ceil(args.modules * RATIOS[role] / (families_of[role] * KEPT_SHARE))
            for name, role in roles.items()}


def make_legacy(args, client, run=sandbox):
    found = families(args.split)
    index, count = map(int, args.shard.split("/"))
    names = [n for i, n in enumerate(sorted(found)) if i % count == index - 1]
    if args.families:
        names = [n for n in names if n in args.families]
    tag = re.sub(r"\W+", "", args.model.split("/")[-1]).lower()
    counts = modules_per_family(found, args)
    done = {row["id"] for row in read_rows([args.out])}
    jobs = [(n, k) for n in names for k in range(args.first, args.first + counts[n]) if f"{n}-{tag}-{k:03d}" not in done]

    def write_one(job):
        name, k = job
        rng = random.Random(f"{name}:{tag}:{k}")
        ref, algorithm, style, prompt = legacy_prompt(found[name], rng)
        answer = client.ask([{"role": "user", "content": prompt}], 0.9, k)
        return ref, algorithm, style, answer

    tally = collections.Counter()
    for chunk in batches(jobs, client, write_one):
        candidates = []
        for (name, k), (ref, algorithm, style, answer) in chunk:
            codes = [b for lang, b in grade.FENCE.findall(answer or "") if lang == "python"]
            if len(codes) != 1:
                tally["no single code block"] += 1
                continue
            codes[0] = codes[0].replace(GROUP_SLOT, GROUP_HEX)
            if reason := rejection(codes[0], ref):
                tally[reason.split(" [")[0]] += 1
                continue
            row = {key: ref[key] for key in
                   ("family", "role", "decision", "roles", "legacy_data", "contract", "tests")}
            candidates.append({"id": f"{name}-{tag}-{k:03d}", **row, "code": codes[0],
                               "model": args.model, "algorithm": algorithm, "style": style})
        verdicts = run([(c["code"], c["tests"]) for c in candidates])
        kept = [c for c in candidates if verdicts[(c["code"], c["tests"])] is True]
        tally["tests failed"] += len(candidates) - len(kept)
        tally["kept"] += len(kept)
        append_rows(args.out, kept)
        print(dict(tally), "|", client.spent())
    print("distinct modules by family:", json.dumps(distinct_by_family(read_rows([args.out])), indent=1))
    return tally


def teacher_system():
    card = (PROMPTS / "reference_card.txt").read_text(encoding="utf-8").strip()
    rules = (PROMPTS / "rules.txt").read_text(encoding="utf-8").strip()
    gotchas = (PROMPTS / "gotchas.txt").read_text(encoding="utf-8").strip()
    template = (PROMPTS / "teacher.txt").read_text(encoding="utf-8").strip()
    # the student prompt carries the answer schema the grader expects
    return (template.format(reference_card=card, migration_map=rules, gotchas=gotchas)
            + "\n\n" + run_eval.SYSTEM)


def role_hint(item):
    """The roles the grader expects, told to the teacher only; the training row never carries this."""
    if item["decision"] == "no_change":
        return ""
    default = ["key_transport", "signature"] if item["role"] == "mixed" else [item["role"]]
    roles = ", ".join(item.get("roles") or default)
    hint = (f"\n\nIn this module the vulnerable cryptography plays these roles: {roles}. "
            "Use only them for vulnerable findings, and do not mention that you were told.")
    if item.get("legacy_data"):
        hint += (" Data and keys written by the old code already exist and must stay readable: keep a read path for "
                 "them in the same functions, accepting the old key objects and old formats, while everything new uses "
                 "the new algorithms. Old keys and old formats are only for reading and verifying: never sign, "
                 "encrypt or otherwise create new data with an old key or an old algorithm, and refuse an old private "
                 "key handed to a function that creates new data. Never log or print a key, seed, shared secret or "
                 "derived key. Do not mention that you were told.")
    return hint


def unsafe(answer, item):
    """Why an answer that passes the tests is still not one to learn from, or None. A flaw the input already had
    is not counted: the task is to change the public-key code."""
    codes = [b for lang, b in grade.FENCE.findall(answer) if lang == "python"]
    if not codes:
        return None
    code = codes[-1]
    if name := static_check.logged_secret(code):
        return f"logs {name}"
    if static_check.fixed_nonce(code) and not static_check.fixed_nonce(item["code"]):
        return "fixed nonce"
    if static_check.asserts_in_functions(code) > static_check.asserts_in_functions(item["code"]):
        return "check made with assert"
    return None


def training_gold(family):
    """The reference solution of a training scenario. Exits for any scenario that is not one, so an eval
    scenario's solution never reaches a prompt."""
    eval_names = set(yaml.safe_load((PQC / "splits.yaml").read_text(encoding="utf-8"))["eval"])
    for root in [PQC, *sorted((PQC / "extra").glob("*"))]:
        spec = root / "scenarios" / f"{family}.yaml"
        if spec.exists():
            if family in eval_names or yaml.safe_load(spec.read_text(encoding="utf-8"))["split"] != "train":
                break
            return (root / "gold" / f"{family}.py").read_text(encoding="utf-8")
    sys.exit(f"--show-gold refuses {family}: not a training scenario")


def gold_note(gold):
    """The training scenario's solution, told to the teacher only; the training row never carries it."""
    return ("\n\nHere is a correct migration of another module from the same scenario, so you can see what it must "
            "do. Do not copy it: migrate the module you are given, keeping its own structure, names, style and byte "
            "formats, and do not mention this example.\n"
            f"```python\n{gold}```")


def retry_note(output):
    return ("Your module failed the hidden tests. The last lines of their output:\n"
            f"```text\n{output}\n```\n"
            "Fix the module and give your whole answer again, in the same format. Write it as a first answer: "
            "do not mention the tests, this output or an earlier attempt.")


def output_tail(output, lines=40):
    return "\n".join(output.splitlines()[-lines:])


HINT_WORDS = re.compile(r"reference solution|reference implementation|(previous|earlier) (answer|attempt)"
                        r"|hidden tests?|test output|traceback|you were (shown|told)|do not copy", re.I)


def hint_leak(answer, outputs, earlier):
    """Why an answer carries feedback the student will not get, or None. A line of test output counts only if no
    earlier answer already had it, since tracebacks quote the module's own code."""
    if found := HINT_WORDS.search(answer):
        return f"mentions {found.group().lower()!r}"
    for output in outputs:
        for line in output.splitlines():
            line = line.strip()
            if len(line) >= 25 and line in answer and not any(line in e for e in earlier):
                return "repeats the test output"
    return None


def similarity(answer, gold):
    """Estimated shingle Jaccard similarity between the answer's code and the solution shown."""
    codes = [b for lang, b in grade.FENCE.findall(answer) if lang == "python"]
    return round(signature_of(codes[-1]).jaccard(signature_of(gold)), 3) if codes else None


def similarity_report(values):
    values = sorted(values)
    return {"answers": len(values), "mean": round(sum(values) / len(values), 3),
            "median": values[len(values) // 2], "max": values[-1],
            "at or above 0.6": sum(v >= 0.6 for v in values), "at or above 0.8": sum(v >= 0.8 for v in values)}


def make_answers(args, client, run=sandbox, run_logged=sandbox_logged):
    """With --retries, a failed answer goes back to the teacher with the test output; only the last answer is kept,
    with no feedback in it. With --show-gold, the teacher sees the training scenario's solution."""
    items = {row["id"]: row for row in read_rows(args.legacy)}
    done = {(r["id"], r["model"], r["sample"]) for r in read_rows([args.out])}
    jobs = [(i, s) for i in sorted(items) for s in range(args.samples) if (i, args.model, s) not in done]
    golds = {items[i]["family"]: training_gold(items[i]["family"]) for i, _ in jobs} if args.show_gold else {}
    system = teacher_system()

    def first_messages(item_id):
        item = items[item_id]
        shown = gold_note(golds[item["family"]]) if args.show_gold else ""
        return [{"role": "system", "content": system + role_hint(item) + shown},
                {"role": "user", "content": run_eval.user_prompt(item)}]

    def ask(messages, sample):
        answer = client.ask(messages, 0.7, sample)
        # the teacher writes U+2011 for hyphens, which is a syntax error inside a bytes literal
        return answer and answer.replace("\u2011", "-")

    def teach_one(job):
        item_id, sample = job
        return ask(first_messages(item_id), sample)

    def execute(pairs):
        if not args.retries:
            return {pair: (verdict, "") if verdict is not None else None for pair, verdict in run(pairs).items()}
        return run_logged(pairs)

    tally = collections.Counter()
    similar = []
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for chunk in batches(jobs, client, teach_one):
            attempts = [{"id": item_id, "sample": sample, "messages": first_messages(item_id), "answer": answer,
                         "outputs": [], "earlier": []}
                        for (item_id, sample), answer in chunk if answer is not None]
            rows = []
            for attempt in range(args.retries + 1):
                graded = []
                for a in attempts:
                    needed = []
                    verdict = grade.grade(a["answer"], items[a["id"]], run=lambda c, t: needed.append((c, t)) or True)
                    graded.append((a, {"id": a["id"], "model": args.model, "sample": a["sample"],
                                       "answer": a["answer"], **verdict}, needed[0] if needed else None))
                verdicts = execute([pair for _, _, pair in graded if pair])
                again = []
                for a, row, pair in graded:
                    if pair and verdicts[pair] is None:
                        continue  # the sandbox failed, not the answer: leave it for a rerun
                    if pair and not verdicts[pair][0]:
                        row.update(ok=False, step="execution", reason="hidden tests failed")
                        if attempt < args.retries:
                            again.append((a, output_tail(verdicts[pair][1])))
                            continue
                    if row["ok"] and (reason := unsafe(row["answer"], items[row["id"]])):
                        row.update(ok=False, step="security", reason=reason)
                    if row["ok"] and (args.retries or args.show_gold) and (
                            reason := hint_leak(row["answer"], a["outputs"], a["earlier"])):
                        row.update(ok=False, step="leak", reason=reason)
                    if args.retries:
                        row["attempts"] = attempt + 1
                    if args.show_gold:
                        row["shown_gold"] = True
                        if row["ok"]:
                            row["gold_similarity"] = similarity(row["answer"], golds[items[row["id"]]["family"]])
                            similar.append(row["gold_similarity"])
                    tally[("verified" + (f" on try {attempt + 1}" if attempt else "")) if row["ok"]
                          else f"rejected at {row['step']}"] += 1
                    rows.append(row)
                if not again:
                    break
                for a, output in again:
                    a["messages"] += [{"role": "assistant", "content": a["answer"]},
                                      {"role": "user", "content": retry_note(output)}]
                    a["outputs"].append(output)
                    a["earlier"].append(a["answer"])
                replies = list(pool.map(lambda pair: ask(pair[0]["messages"], pair[0]["sample"]), again))
                attempts = []
                for (a, _), reply in zip(again, replies):
                    if reply is None:  # the request failed: keep the last failed answer
                        row = {"id": a["id"], "model": args.model, "sample": a["sample"], "answer": a["earlier"][-1],
                               "ok": False, "step": "execution", "reason": "hidden tests failed",
                               "attempts": attempt + 1}
                        if args.show_gold:
                            row["shown_gold"] = True
                        tally["rejected at execution"] += 1
                        rows.append(row)
                        continue
                    a["answer"] = reply
                    attempts.append(a)
            append_rows(args.out, rows)
            print(dict(tally), "|", client.spent())
    if similar:
        print("similarity of passing answers to the solution shown:",
              json.dumps(similarity_report(similar)))
    return tally


def signature_of(code):
    import datasketch

    sketch = datasketch.MinHash(num_perm=128)
    sketch.update_batch([" ".join(s).encode() for s in dedup.shingles(code)])
    return sketch


def drop_near_copies(items, threshold, against=()):
    """Keep the first of each near-duplicate group, and nothing close to a module in `against`."""
    import datasketch

    index = datasketch.MinHashLSH(threshold=threshold, num_perm=128)
    for n, code in enumerate(against):
        index.insert(f"against-{n}", signature_of(code))
    kept = []
    for item in items:
        sketch = signature_of(item["code"])
        if not index.query(sketch):
            kept.append(item)
            index.insert(item["id"], sketch)
    return kept


def balance(items, rng):
    """The largest subset with the target class ratios; all of a class is used where it is the limit."""
    groups = collections.defaultdict(list)
    for item in items:
        groups[item["role"]].append(item)
    total = min(len(groups[role]) / share for role, share in RATIOS.items())
    out = []
    for role, share in RATIOS.items():
        out += rng.sample(groups[role], int(total * share + 1e-9))
    return out


def hold_out(items, count, rng):
    """`count` modules taken in turn from every family."""
    queues = collections.defaultdict(list)
    for item in rng.sample(items, len(items)):
        queues[item["family"]].append(item)
    held = []
    while len(held) < count and any(queues.values()):
        for family in sorted(queues):
            if queues[family] and len(held) < count:
                held.append(queues[family].pop())
    return held


def chat(item, answer=None):
    messages = [{"role": "system", "content": run_eval.SYSTEM},
                {"role": "user", "content": run_eval.user_prompt(item)}]
    return messages + ([{"role": "assistant", "content": answer}] if answer is not None else [])


ITEM_COLUMNS = ("id", "family", "role", "roles", "decision", "legacy_data", "contract", "code", "tests")


def exam(args):
    """The frozen exam: the hand-written eval modules, then generated ones that are not near-copies of them."""
    written = [item for name, items in sorted(families("eval").items()) for item in items]
    generated = drop_near_copies(read_rows(args.eval_legacy), 0.8, against=[i["code"] for i in written])
    if args.per_family:
        taken = collections.Counter()
        capped = []
        for item in generated:
            taken[item["family"]] += 1
            if taken[item["family"]] <= args.per_family:
                capped.append(item)
        generated = capped
    rows = [{k: item[k] for k in ITEM_COLUMNS} for item in written + generated]
    out = pathlib.Path(args.out)
    out.unlink(missing_ok=True)
    append_rows(out, rows)
    report = {"items": len(rows), "hand-written": len(written), "generated": len(generated),
              "by role": dict(collections.Counter(r["role"] for r in rows))}
    print(json.dumps(report, indent=1))
    return report


def build(args):
    rng = random.Random(0)
    items = {row["id"]: row for row in read_rows(args.legacy)}
    answers = collections.defaultdict(list)
    for row in read_rows(args.answers):
        if row["id"] in items:
            if row["ok"] and unsafe(row["answer"], items[row["id"]]):  # answers saved before this check existed
                row = {**row, "ok": False}
            answers[row["id"]].append(row)

    reference_eval = [i["code"] for found in families("eval").values() for i in found]
    eval_items = drop_near_copies(read_rows(args.eval_legacy), 0.8)
    # Familiar scenarios, never trained on. Taken whether or not the teacher solved them, as eval items are.
    seen = hold_out(drop_near_copies([items[i] for i in sorted(items)], 0.8), args.seen, rng)
    solved = [items[i] for i in sorted(answers) if any(a["ok"] for a in answers[i])]
    unique = drop_near_copies(solved, 0.8, against=[i["code"] for i in seen])
    unique = drop_near_copies(unique, 0.6, against=reference_eval + [i["code"] for i in eval_items])
    chosen = balance(unique, rng)

    train, meta, dpo = [], [], []
    for item in chosen:
        good = [a for a in answers[item["id"]] if a["ok"]][:2]
        bad = [a for a in answers[item["id"]] if not a["ok"]]
        for n, answer in enumerate(good):
            row_id = f"{item['id']}-t{n}"
            train.append({"id": row_id, "messages": chat(item, answer["answer"])})
            meta.append({"id": row_id, "family": item["family"], "role": item["role"],
                         "legacy_model": item.get("model"), "teacher": answer["model"]})
        if good and bad:
            dpo.append({"id": item["id"], "prompt": chat(item),
                        "chosen": [{"role": "assistant", "content": good[0]["answer"]}],
                        "rejected": [{"role": "assistant", "content": rng.choice(bad)["answer"]}]})
    if args.general:
        general = read_rows([args.general])
        train += general[: round(len(train) * 0.15 / 0.85)]
    rng.shuffle(train)

    out = pathlib.Path(args.out)
    for name, rows in (("train", train), ("train_meta", meta), ("dpo", dpo),
                       ("eval", [{k: i[k] for k in ITEM_COLUMNS} for i in eval_items]),
                       ("seen", [{k: i[k] for k in ITEM_COLUMNS} for i in seen])):
        (out / f"{name}.jsonl").unlink(missing_ok=True)
        append_rows(out / f"{name}.jsonl", rows)
    report = {"modules with a verified answer": len(solved), "after dedup": len(unique),
              "after balancing": len(chosen), "train rows": len(train), "dpo pairs": len(dpo),
              "eval items": len(eval_items), "seen-family items": len(seen),
              "distinct modules by family": distinct_by_family(list(items.values())),
              "by role before balancing": dict(collections.Counter(i["role"] for i in unique))}
    print(json.dumps(report, indent=1))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("legacy", "teach"):
        p = commands.add_parser(name)
        p.add_argument("--provider", choices=PROVIDERS, required=True)
        p.add_argument("--model", required=True, help="an open-weights model")
        p.add_argument("--out", required=True)
        p.add_argument("--max-usd", type=float, help="stop once OpenRouter reports this much")
        p.add_argument("--max-mtokens", type=float, help="stop after this many million tokens (any provider)")
    p = commands.choices["legacy"]
    p.add_argument("--split", choices=["train", "eval"], required=True)
    size = p.add_mutually_exclusive_group(required=True)
    size.add_argument("--per-family", type=int, help="the same number of modules in every family")
    size.add_argument("--modules", type=int, help="balanced modules wanted in all, over every shard")
    p.add_argument("--shard", default="1/1", help="your part of the families, e.g. 2/2")
    p.add_argument("--first", type=int, default=0, help="number the new modules from here, to add to an earlier run")
    p.add_argument("--families", nargs="+")
    p = commands.choices["teach"]
    p.add_argument("--legacy", nargs="+", required=True)
    p.add_argument("--samples", type=int, default=3)
    p.add_argument("--show-gold", action="store_true",
                   help="show the teacher the training scenario's solution (refuses eval scenarios)")
    p.add_argument("--retries", type=int, default=0,
                   help="send a failed answer back with the last 40 lines of test output, this many times")
    p = commands.add_parser("build")
    p.add_argument("--legacy", nargs="+", required=True)
    p.add_argument("--answers", nargs="+", required=True)
    p.add_argument("--eval-legacy", nargs="+", default=[])
    p.add_argument("--general", help="jsonl of general chat rows (datagen/mix_ultrachat.py)")
    p.add_argument("--seen", type=int, default=60, help="training-family modules held back for scoring")
    p.add_argument("--out", required=True)
    p = commands.add_parser("exam")
    p.add_argument("--eval-legacy", nargs="+", required=True)
    p.add_argument("--per-family", type=int, help="keep at most this many generated modules per family")
    p.add_argument("--out", required=True)
    args = parser.parse_args()
    if args.command == "exam":
        exam(args)
    elif args.command == "build":
        build(args)
    else:
        client = Client(args.provider, args.model, args.max_usd, args.max_mtokens)
        (make_legacy if args.command == "legacy" else make_answers)(args, client)


if __name__ == "__main__":
    main()
