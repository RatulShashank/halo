"""Fetches 450 general chats from UltraChat (MIT) inside a Modal container and saves the text.

usage: modal run pqc/datagen/mix_ultrachat.py   -> pqc/data/general.jsonl
"""

import json
import pathlib

import modal

app = modal.App("pqc-general-data")
image = modal.Image.debian_slim(python_version="3.12").pip_install("datasets==5.2.0")


@app.function(image=image, timeout=900)
def sample(count: int) -> list:
    from datasets import load_dataset

    data = load_dataset("HuggingFaceH4/ultrachat_200k", split="train_sft").shuffle(seed=0).select(range(count))
    return [{"id": f"uc_{i}", "messages": row["messages"]} for i, row in enumerate(data)]


@app.local_entrypoint()
def main(count: int = 450):
    out = pathlib.Path(__file__).resolve().parents[1] / "data" / "general.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = sample.remote(count)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print(f"wrote {len(rows)} rows to {out}")
