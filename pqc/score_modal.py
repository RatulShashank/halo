"""Scores a model on one Modal H100 with the public Halo image. Generated code runs in the sandbox, not on the GPU.

usage: python pqc/score_modal.py --out results/base.json                      untrained model, its own format
       python pqc/score_modal.py --checkpoint /mnt/halo/checkpoints/RUN/checkpoint-N --out results/RUN.json

A checkpoint is a merged model on the `halo-runs` volume. It is asked in the format it was trained on
(the training chat template); the untrained model gets its native template with a reasoning effort.
Items are the eval families unless --data names a jsonl of items (pipeline.py build -> eval.jsonl).
"""

import argparse
import json
import pathlib
import sys

import modal

PQC = pathlib.Path(__file__).resolve().parent
TEMPLATE = PQC.parent / "jinja-templates" / "gpt-oss" / "gpt-oss-multiturn.jinja"
BASE = "openai/gpt-oss-20b"
VOLUME = "/mnt/halo"

app = modal.App("pqc-score")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": f"{VOLUME}/hf"})
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)
FINAL = "<|channel|>final<|message|>"


@app.function(image=image, gpu="H100", timeout=40 * 60, retries=0, volumes={VOLUME: volume},
              secrets=[modal.Secret.from_name("huggingface-secret")])
def generate(model_path, template, requests, batch_size=8):
    """requests: [{messages, seed, effort}]. Returns one {answer, finish} each, in order."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, Mxfp4Config

    volume.reload()
    tokenizer = AutoTokenizer.from_pretrained(model_path, padding_side="left")
    # The release ships MXFP4 experts; a trained checkpoint is already bf16.
    extra = {} if template else {"quantization_config": Mxfp4Config(dequantize=True)}
    # eager keeps whatever attention sinks the checkpoint holds, live or neutralized
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.bfloat16, device_map="cuda", attn_implementation="eager", **extra).eval()
    model.config.output_router_logits = False  # saved by training; its loss breaks batched generation

    def prompt(request):
        options = {"chat_template": template} if template else {"reasoning_effort": request["effort"]}
        return tokenizer.apply_chat_template(request["messages"], tokenize=False, add_generation_prompt=True, **options)

    replies = []
    for start in range(0, len(requests), batch_size):
        batch = requests[start:start + batch_size]
        torch.manual_seed(batch[0]["seed"] * 100_000 + start)
        inputs = tokenizer([prompt(r) for r in batch], return_tensors="pt", padding=True,
                           add_special_tokens=False).to("cuda")
        with torch.inference_mode():
            output = model.generate(**inputs, max_new_tokens=6144, do_sample=True, temperature=0.7, top_p=0.95,
                                    pad_token_id=tokenizer.pad_token_id)
        for row in output[:, inputs["input_ids"].shape[1]:]:
            text = tokenizer.decode(row, skip_special_tokens=False)
            finished = "<|return|>" in text
            text = text.split("<|return|>")[0]
            if not template:
                text = text.split(FINAL)[-1] if FINAL in text else ""
            replies.append({"answer": text, "finish": "stop" if finished else "length"})
        print(f"{len(replies)}/{len(requests)}", flush=True)
    return replies


def main():
    sys.path[:0] = [str(PQC), str(PQC / "eval"), str(PQC / "datagen")]
    import run_eval

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checkpoint", help="path on the halo-runs volume; omit for the untrained model")
    parser.add_argument("--data", help="jsonl of items; default: the eval families")
    parser.add_argument("--effort", default="low", help="untrained model only")
    parser.add_argument("--seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    if args.data:
        items = [json.loads(line) for line in pathlib.Path(args.data).read_text(encoding="utf-8").splitlines()]
    else:
        items = list(run_eval.family_items(split="eval"))
    items = {i["id"]: i for i in items}
    jobs = [(i, s) for i in items.values() for s in args.seeds]
    system = run_eval.system_prompt([])
    requests = [{"messages": [{"role": "system", "content": system},
                              {"role": "user", "content": run_eval.user_prompt(i)}],
                 "seed": s, "effort": args.effort} for i, s in jobs]
    template = TEMPLATE.read_text(encoding="utf-8") if args.checkpoint else None
    with modal.enable_output(), app.run():
        replies = generate.remote(args.checkpoint or BASE, template, requests)

    effort = "trained format" if args.checkpoint else args.effort
    rows = [{"id": i["id"], "role": i["role"], "effort": effort, "seed": s, **reply}
            for (i, s), reply in zip(jobs, replies)]
    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    def save(summary):
        out.write_text(json.dumps({"model": args.checkpoint or BASE, "server": "transformers eager, Halo 1.3.0 image, 1x H100", "summary": summary,
                                   "rows": rows}, indent=1) + "\n", encoding="utf-8")

    save(None)  # keep the answers even if execution fails
    run_eval.score(rows, items, "modal")
    summary = run_eval.summarise(rows)
    save(summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
