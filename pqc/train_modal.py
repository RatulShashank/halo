"""LoRA SFT with Halo 1.3.0 on one 8x H100 Modal node (human-docs/modal.md). gpt-oss-20b by default.

usage: modal run pqc/train_modal.py::check --data pqc/data/built2/train_v2.jsonl    CPU only
       modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl    8x H100, about $32 an hour
       add  --family ministral3  or  --family gemma4  to train another model (eval/profiles.py)

`check` reads the config with Halo's own parser and renders every row as training will.
`--max-steps N` makes a short trial run. The data file is uploaded to the Modal volume.
A run never writes into a folder that already holds files, so a finished model cannot be overwritten.
A LoRA run of another family is merged into a full model afterwards, in <run>/merged.
"""

import json
import pathlib
import sys

import modal

PQC = pathlib.Path(__file__).resolve().parent
VOLUME = "/mnt/halo"

app = modal.App("pqc-train")
check_app = modal.App("pqc-train-check")  # separate, so checking needs no Hugging Face secret
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "CUDA_DEVICE_MAX_CONNECTIONS": "1",
          "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True", "HF_HOME": f"{VOLUME}/hf",
          "HF_DATASETS_CACHE": f"{VOLUME}/hf/datasets", "TMPDIR": "/tmp",
          "HALO_DATA_ROOT": VOLUME})
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)
secrets = [modal.Secret.from_name("huggingface-secret")]


def write_config(text, data_name, run_name, max_steps, epochs=0):
    """The committed config with this run's data file, output folder and length."""
    import yaml

    config = yaml.safe_load(text)
    config["dataset"] = [f"{VOLUME}/data/{data_name}"]
    config["output_dir"] = f"{VOLUME}/checkpoints/{run_name}"
    if epochs:
        config["num_train_epochs"] = epochs
    if max_steps:
        config |= {"max_steps": max_steps, "eval_strategy": "no", "warmup_steps": 2}
    path = pathlib.Path("/tmp/pqc-sft.yaml")
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path, config


@check_app.function(image=image, cpu=4, memory=8192, timeout=1800, volumes={VOLUME: volume})
def check_remote(config_text, data_name, prompt_tail=""):
    import datasets
    from transformers import AutoTokenizer, TrainingArguments  # noqa: F401
    from trl import SFTConfig

    from halo.configs.parallelism_arguments import ParallelismArguments
    from halo.configs.parser import HaloArgumentParser
    from halo.configs.script_arguments import ModelArguments
    from halo.configs.sft import SFTScriptArguments

    volume.reload()
    path, config = write_config(config_text, data_name, "check", None)
    parser = HaloArgumentParser((SFTScriptArguments, SFTConfig, ModelArguments, ParallelismArguments))
    parser.parse_dict(config | {"use_cpu": True})  # bf16 is refused on a CPU host without it

    tokenizer = AutoTokenizer.from_pretrained(config["model_name_or_path"])
    if "chat_template" in config:
        tokenizer.chat_template = pathlib.Path("/workspace", config["chat_template"]).read_text(encoding="utf-8")
    rows = datasets.load_dataset("json", data_files=config["dataset"][0], split="train")
    marker = config["assistant_message_template"]
    lengths, unmarked, prompt_differs, first_difference = [], 0, 0, None
    for row in rows:
        text = tokenizer.apply_chat_template(row["messages"], tokenize=False)
        unmarked += marker not in text
        # at scoring time the model is given everything up to its answer: that must be how training rows begin
        asked = tokenizer.apply_chat_template(row["messages"][:-1], tokenize=False, add_generation_prompt=True)
        asked = asked.removesuffix(prompt_tail) if prompt_tail else asked
        if not text.startswith(asked):
            prompt_differs += 1
            if first_difference is None:  # the first place the two renders part, in template tokens
                at = next((i for i, (a, b) in enumerate(zip(asked, text)) if a != b), min(len(asked), len(text)))
                first_difference = {"scoring_prompt": asked[max(0, at - 60):at + 90], "training_row": text[max(0, at - 60):at + 90]}
        lengths.append(len(tokenizer(text, add_special_tokens=False)["input_ids"]))
    lengths.sort()
    return {"config": "parsed", "rows": len(lengths), "median_tokens": lengths[len(lengths) // 2],
            "longest": lengths[-1], "over_max_length": sum(n > config["max_length"] for n in lengths),
            "without_answer_marker": unmarked, "prompt_differs_from_training_row": prompt_differs,
            "first_difference": first_difference, "total_tokens": sum(lengths)}


@app.function(image=image, gpu="H100:8", timeout=45 * 60, retries=0, volumes={VOLUME: volume}, secrets=secrets)
def train_remote(config_text, data_name, run_name, max_steps, epochs=0, train_args=(), merge=False):
    """The timeout caps one job at about $24."""
    import subprocess

    volume.reload()
    path, config = write_config(config_text, data_name, run_name, max_steps, epochs)
    out = pathlib.Path(config["output_dir"])
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} already holds files: pick a new --run-name, a finished model is never overwritten")
    command = ["torchrun", "--nproc_per_node=8", "scripts/training/sft.py", str(path), *train_args]
    code = subprocess.run(command, cwd="/workspace").returncode
    if code == 0 and merge:
        last = max(out.glob("checkpoint-*"), key=lambda c: int(c.name.split("-")[1]))
        code = subprocess.run(["python", "scripts/after_training/merge_peft_adapters.py", "--adapter_dir", str(last),
                               "--output_dir", str(out / "merged")], cwd="/workspace").returncode
    volume.commit()
    return code


def family_profile(family):
    """Local only: the container holds this file alone, so the profile is read here and passed on."""
    sys.path.insert(0, str(PQC / "eval"))
    import profiles

    return profiles.get(family)


def upload(data):
    path = pathlib.Path(data)
    with volume.batch_upload(force=True) as batch:
        batch.put_file(path, f"/data/{path.name}")
    return path.name


@check_app.local_entrypoint()
def check(data: str, family: str = "gptoss"):
    profile = family_profile(family)
    print(json.dumps(check_remote.remote(profile.config_path.read_text(encoding="utf-8"), upload(data), profile.prompt_tail),
                     indent=1))


@app.local_entrypoint()
def train(data: str, run_name: str = "", max_steps: int = 0, epochs: float = 0, family: str = "gptoss"):
    profile = family_profile(family)
    run_name = run_name or f"pqc-{family}-lora"
    config = profile.config_path.read_text(encoding="utf-8")
    if code := train_remote.remote(config, upload(data), run_name, max_steps, epochs, profile.train_args,
                                   profile.merge):
        raise SystemExit(code)
    print(f"done: volume halo-runs, checkpoints/{run_name}" + ("/merged" if profile.merge else ""))
