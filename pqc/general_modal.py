"""Does training change what the model does on public tests? HumanEval+ and IFEval, untrained against trained.

usage: python pqc/general_modal.py --selftest                       the graders on known answers, CPU only, cents
       python pqc/general_modal.py --out results/general/base.json                      the untrained model
       python pqc/general_modal.py --checkpoint <HF repo> --out results/general/run3.json   a trained one
       python pqc/general_modal.py --family ministral3 ...            the same for another family (profiles.py)

Both models get the same plain user message and decode greedily, up to 3,072 new tokens; the untrained one at low
reasoning, as in the exam. The datasets are fetched and graded inside Modal, never on this machine. HumanEval+ code runs
in a Modal container. Generation: one H100. Greedy replies that never stop run to the limit, so a batch takes as long as its longest one:
about 7 minutes a batch of 96, eight batches.
"""

import argparse
import json
import pathlib
import sys

import modal

PQC = pathlib.Path(__file__).resolve().parent
VOLUME = "/mnt/halo"
MAX_NEW = 3072
BATCH = 96
HE_ASK = "Please provide a self-contained Python script that solves the following problem in a markdown code block:\n```\n{}\n```\n"

app = modal.App("pqc-general")
gpu_image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": f"{VOLUME}/hf"})
    .add_local_file(PQC / "eval" / "generate.py", "/root/generate.py")
    .add_local_file(PQC / "eval" / "lint.py", "/root/lint.py")
    .add_local_file(PQC / "eval" / "profiles.py", "/root/profiles.py")
)
cpu_image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("evalplus", "datasets", "langdetect", "immutabledict", "nltk", "absl-py")
    .pip_install("lm_eval", extra_options="--no-deps")
    .run_commands("python -c \"import nltk; nltk.download('punkt_tab'); nltk.download('punkt')\"")
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)


def ifeval_utils():
    """lm-eval's IFEval checker without the rest of the harness, whose package init needs a dozen unrelated libraries."""
    import importlib
    import importlib.util
    import types

    if "lm_eval.tasks.ifeval.utils" in sys.modules:
        return sys.modules["lm_eval.tasks.ifeval.utils"]
    root = pathlib.Path(importlib.util.find_spec("lm_eval").submodule_search_locations[0])
    for name, folder in (("lm_eval", root), ("lm_eval.tasks", root / "tasks")):
        package = types.ModuleType(name)
        package.__path__ = [str(folder)]
        sys.modules[name] = package
    return importlib.import_module("lm_eval.tasks.ifeval.utils")


@app.function(image=cpu_image, timeout=1800)
def prepare():
    """The prompts of both tests; the graders need the same datasets, so they are fetched where they are graded."""
    from datasets import load_dataset
    from evalplus.data import get_human_eval_plus

    humaneval = [{"id": k, "prompt": HE_ASK.format(v["prompt"].strip())} for k, v in get_human_eval_plus().items()]
    ifeval = [{"id": str(r["key"]), "prompt": r["prompt"]} for r in load_dataset("google/IFEval", split="train")]
    return {"humaneval": humaneval, "ifeval": ifeval}


@app.function(image=cpu_image, timeout=3600, cpu=4)
def grade(answers):
    """answers: {"humaneval": {task: reply}, "ifeval": {key: reply}}. Returns the scores and a verdict per item."""
    import subprocess
    import tempfile

    from datasets import load_dataset
    from evalplus.data import get_human_eval_plus
    from evalplus.sanitize import sanitize
    utils = ifeval_utils()
    problems = get_human_eval_plus()
    work = pathlib.Path(tempfile.mkdtemp())
    samples = work / "samples.jsonl"
    samples.write_text("".join(json.dumps({"task_id": t, "solution": sanitize(answers["humaneval"].get(t, ""), p["entry_point"])}) + "\n"
                               for t, p in problems.items()), encoding="utf-8")
    subprocess.run(["evalplus.evaluate", "--dataset", "humaneval", "--samples", str(samples), "--i-just-wanna-run"],
                   check=True, cwd=work)
    results = json.loads((work / "samples_eval_results.json").read_text(encoding="utf-8"))["eval"]
    he = {t: {"base": all(r["base_status"] == "pass" for r in rs), "plus": all(r["plus_status"] == "pass" for r in rs)}
          for t, rs in results.items()}
    ifs = {}
    for doc in load_dataset("google/IFEval", split="train"):
        r = utils.process_results(doc, [answers["ifeval"].get(str(doc["key"]), "")])
        ifs[str(doc["key"])] = {"strict": bool(r["prompt_level_strict_acc"]), "loose": bool(r["prompt_level_loose_acc"]),
                                "inst_strict": list(map(bool, r["inst_level_strict_acc"])), "inst_loose": list(map(bool, r["inst_level_loose_acc"]))}
    rate = lambda rows, k: round(100 * sum(v[k] for v in rows) / len(rows), 1)
    insts = [x for v in ifs.values() for x in v["inst_strict"]]
    return {"scores": {"humaneval_base": rate(he.values(), "base"), "humaneval_plus": rate(he.values(), "plus"),
                       "ifeval_prompt_strict": rate(ifs.values(), "strict"), "ifeval_prompt_loose": rate(ifs.values(), "loose"),
                       "ifeval_instruction_strict": round(100 * sum(insts) / len(insts), 1)},
            "items": {"humaneval": he, "ifeval": ifs}}


@app.function(image=gpu_image, gpu="H100", timeout=5 * 60 * 60, retries=0, volumes={VOLUME: volume},
              secrets=[modal.Secret.from_name("huggingface-secret")])
def generate_remote(model_path, template, requests, name, batch_size=BATCH, family="gptoss"):
    import sys as _sys

    _sys.path.insert(0, "/root")
    import generate
    import profiles

    profile = profiles.get(family)
    if profile.native:  # these run on SDPA, whose cuDNN backend faults on Hopper; the exam was scored this way
        from halo.models.attention.backend_setup import ensure_cudnn_sdpa_off_on_affected_hopper  # noqa: PLC0415

        ensure_cudnn_sdpa_off_on_affected_hopper()

    volume.reload()
    replies = generate.generate(model_path, requests, template, batch_size, 0.0, 0, None, profile,
                                max_new_tokens=MAX_NEW)
    saved = pathlib.Path(VOLUME) / "scores" / f"{name}.json"
    saved.parent.mkdir(exist_ok=True)
    saved.write_text(json.dumps(replies), encoding="utf-8")
    volume.commit()
    return replies


@app.function(image=cpu_image, timeout=1800)
def canonical():
    """The graders' own check: the reference solutions must score 100%, empty answers 0%."""
    from evalplus.data import get_human_eval_plus

    problems = get_human_eval_plus()
    right = {t: "```python\n" + p["prompt"] + p["canonical_solution"] + "\n```" for t, p in problems.items()}
    from datasets import load_dataset

    easy = {}
    for r in load_dataset("google/IFEval", split="train"):
        if r["instruction_id_list"] == ["change_case:english_lowercase"]:
            easy[str(r["key"])] = "this answer is written entirely in lowercase letters."
        elif r["instruction_id_list"] == ["change_case:english_capital"]:
            easy[str(r["key"])] = "THIS ANSWER IS WRITTEN ENTIRELY IN CAPITAL LETTERS."
    return {"right": right, "empty": {t: "" for t in problems}, "easy": easy}


def main():
    sys.path[:0] = [str(PQC / "eval")]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--checkpoint", help="the trained model (HF repo); omit for the untrained one")
    parser.add_argument("--effort", default="low", help="untrained gpt-oss only")
    parser.add_argument("--family", default="gptoss", help="model family (profiles.py)")
    parser.add_argument("--collect", action="store_true", help="grade the replies a detached job saved on the volume")
    parser.add_argument("--limit", type=int, default=0, help="only this many prompts of each test (a trial)")
    parser.add_argument("--out")
    args = parser.parse_args()
    with modal.enable_output(), app.run(detach=not args.selftest):
        if args.selftest:
            ref = canonical.remote()
            out = grade.remote({"humaneval": ref["right"], "ifeval": ref["easy"]})
            print("reference solutions", json.dumps(out["scores"]))
            print("failed reference tasks", [t for t, v in out["items"]["humaneval"].items() if not (v["base"] and v["plus"])])
            print("one-line IFEval items:", len(ref["easy"]), "passed", sum(v["strict"] for k, v in out["items"]["ifeval"].items() if k in ref["easy"]))
            out = grade.remote({"humaneval": ref["empty"], "ifeval": {}})
            print("empty answers", json.dumps(out["scores"]))
            return
        import generate
        import profiles
        import score_modal

        tests = prepare.remote()
        if args.limit:
            tests = {k: v[: args.limit] for k, v in tests.items()}
        order = [(k, r) for k, rows in tests.items() for r in rows]
        requests = [{"messages": [{"role": "user", "content": r["prompt"]}], "seed": 0, "effort": args.effort} for _, r in order]
        profile = profiles.get(args.family)
        trained_format = args.checkpoint and not profile.native
        template = generate.TEMPLATE.read_text(encoding="utf-8") if trained_format else None
        model = args.checkpoint or profile.base
        name = pathlib.Path(args.out).stem
        if args.collect:
            replies = json.loads(b"".join(volume.read_file(f"scores/{name}.json")))
        else:
            replies = score_modal.wait_for(generate_remote.spawn(model, template, requests, name, BATCH, args.family))
        answers = {k: {} for k in tests}
        for (k, r), reply in zip(order, replies):
            answers[k][r["id"]] = reply["answer"]
        graded = grade.remote(answers)
        out = pathlib.Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        cut = {k: sum(rep["finish"] == "length" for (kk, _), rep in zip(order, replies) if kk == k) for k in tests}
        out.write_text(json.dumps({"model": model, "effort": None if args.checkpoint or profile.native else args.effort, "max_new_tokens": MAX_NEW,
                                   "decoding": "greedy", "prompts": {k: len(v) for k, v in tests.items()}, "ran_out_of_tokens": cut,
                                   **graded, "answers": answers}, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"model": model, "ran_out_of_tokens": cut, **graded["scores"]}, indent=1))


if __name__ == "__main__":
    main()
