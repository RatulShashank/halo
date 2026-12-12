"""Two ways to win back general instruction following without training, on the first IFEval prompts: the released
chat format with reasoning on, and weights blended part of the way back to the released model.

usage: python pqc/general_fix_modal.py          generates both runs' replies and saves them on the halo-runs volume
"""

import pathlib
import time

import modal

PQC = pathlib.Path(__file__).resolve().parent
VOLUME = "/mnt/halo"
RUNS = {"run3": "checkpoints/pqc-gptoss-20b-full3-3ep/checkpoint-138",
        "run5": "checkpoints/pqc-gptoss-20b-full5/checkpoint-180"}
PROMPTS = 100
SHARE = 0.5  # how far each weight moves back to the released one

app = modal.App("pqc-general-fix")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": f"{VOLUME}/hf"})
    .add_local_file(PQC / "eval" / "generate.py", "/root/generate.py")
    .add_local_file(PQC / "eval" / "lint.py", "/root/lint.py")
    .add_local_file(PQC / "eval" / "profiles.py", "/root/profiles.py")
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)


@app.function(image=image, gpu="H100", memory=128 * 1024, timeout=2 * 60 * 60, retries=0,
              volumes={VOLUME: volume}, secrets=[modal.Secret.from_name("huggingface-secret")])
def run(name, checkpoint, requests, template):
    """Saves three variants: released format on the trained weights, then both formats on the blended weights."""
    import json
    import sys

    sys.path.insert(0, "/root")
    import generate
    import torch
    from transformers import AutoTokenizer

    volume.reload()
    _, base = generate.load(generate.BASE, False)
    released = {k: v.detach().to("cpu") for k, v in base.named_parameters()}
    del base
    torch.cuda.empty_cache()
    base_tokenizer = AutoTokenizer.from_pretrained(generate.BASE, padding_side="left")
    tokenizer, model = generate.load(f"{VOLUME}/{checkpoint}", True)
    saved = pathlib.Path(VOLUME) / "scores"

    def ask(variant, stock):
        generate.load = lambda *a, **k: (base_tokenizer if stock else tokenizer, model)
        replies = generate.generate(checkpoint, requests, None if stock else template, PROMPTS, 0.0,
                                    max_new_tokens=3072)
        (saved / f"generalfix_{name}_{variant}.json").write_text(json.dumps(replies), encoding="utf-8")
        volume.commit()
        print(name, variant, "empty replies", sum(not r["answer"].strip() for r in replies),
              "ran out", sum(r["finish"] == "length" for r in replies), flush=True)

    ask("stock", True)
    parameters = dict(model.named_parameters())
    if missing := sorted(set(parameters) ^ set(released))[:5]:
        raise SystemExit(f"the trained and released weights differ in names: {missing}")
    moved = 0
    with torch.no_grad():
        for key, value in parameters.items():
            if "sink" in key:  # training neutralized the attention sinks; a half-way sink means nothing
                continue
            value.lerp_(released[key].to(value.device, value.dtype), SHARE)
            moved += 1
    print(name, "blended", moved, "of", len(parameters), "weights", flush=True)
    ask("blend_trained", False)
    ask("blend_stock", True)


def main():
    import sys

    sys.path[:0] = [str(PQC), str(PQC / "eval")]
    import general_modal
    import generate
    import score_modal

    with general_modal.app.run():
        prompts = general_modal.prepare.remote()["ifeval"][:PROMPTS]
    requests = [{"messages": [{"role": "user", "content": r["prompt"]}], "seed": 0, "effort": "low"} for r in prompts]
    template = generate.TEMPLATE.read_text(encoding="utf-8")
    started = time.time()
    with modal.enable_output(), app.run(detach=True):
        calls = [run.spawn(name, checkpoint, requests, template) for name, checkpoint in RUNS.items()]
        for call in calls:
            score_modal.wait_for(call)
    print(f"done in {(time.time() - started) / 60:.0f} minutes")


if __name__ == "__main__":
    main()
