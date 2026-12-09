"""LoRA SFT of gpt-oss-20b with Halo 1.3.0 on one 8x H100 Modal node (human-docs/modal.md).

usage: modal run pqc/train_modal.py::check --data pqc/data/built/train.jsonl    CPU only
       modal run pqc/train_modal.py::train --data pqc/data/built/train.jsonl    8x H100, about $32 an hour

`check` reads the config with Halo's own parser and renders every row as training will.
`--max-steps N` makes a short trial run. The data file is uploaded to the Modal volume.
"""

import json
import pathlib

import modal

PQC = pathlib.Path(__file__).resolve().parent
CONFIG = PQC.parent / "competition" / "pqc-sft.yaml"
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
def check_remote(config_text, data_name):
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
    tokenizer.chat_template = pathlib.Path("/workspace", config["chat_template"]).read_text(encoding="utf-8")
    rows = datasets.load_dataset("json", data_files=config["dataset"][0], split="train")
    marker = config["assistant_message_template"]
    lengths, unmarked = [], 0
    for row in rows:
        text = tokenizer.apply_chat_template(row["messages"], tokenize=False)
        unmarked += marker not in text
        lengths.append(len(tokenizer(text, add_special_tokens=False)["input_ids"]))
    lengths.sort()
    return {"config": "parsed", "rows": len(lengths), "median_tokens": lengths[len(lengths) // 2],
            "longest": lengths[-1], "over_max_length": sum(n > config["max_length"] for n in lengths),
            "without_answer_marker": unmarked, "total_tokens": sum(lengths)}


@app.function(image=image, gpu="H100:8", timeout=45 * 60, retries=0, volumes={VOLUME: volume}, secrets=secrets)
def train_remote(config_text, data_name, run_name, max_steps, epochs=0):
    """The timeout caps one job at about $24."""
    import subprocess

    volume.reload()
    path, _ = write_config(config_text, data_name, run_name, max_steps, epochs)
    command = ["torchrun", "--nproc_per_node=8", "scripts/training/sft.py", str(path),
               "--attn_implementation=flash_attention_3"]
    code = subprocess.run(command, cwd="/workspace").returncode
    volume.commit()
    return code


def upload(data):
    path = pathlib.Path(data)
    with volume.batch_upload(force=True) as batch:
        batch.put_file(path, f"/data/{path.name}")
    return path.name


@check_app.local_entrypoint()
def check(data: str):
    print(json.dumps(check_remote.remote(CONFIG.read_text(encoding="utf-8"), upload(data)), indent=1))


@app.local_entrypoint()
def train(data: str, run_name: str = "pqc-gptoss-20b-lora", max_steps: int = 0, epochs: float = 0):
    if code := train_remote.remote(CONFIG.read_text(encoding="utf-8"), upload(data), run_name, max_steps, epochs):
        raise SystemExit(code)
    print(f"done: volume halo-runs, checkpoints/{run_name}")
