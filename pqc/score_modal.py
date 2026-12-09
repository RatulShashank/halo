"""Scores a model on one Modal H100 with the public Halo image. Generated code runs in the sandbox, not on the GPU.

usage: python pqc/score_modal.py --out results/base.json                      untrained model, its own format
       python pqc/score_modal.py --checkpoint /mnt/halo/checkpoints/RUN/checkpoint-N --out results/RUN.json

A checkpoint is a merged model on the `halo-runs` volume. It is asked in the format it was trained on
(the training chat template); the untrained model gets its native template with a reasoning effort.
Generation and items are the ones eval/score.py uses; only the place the code runs differs.
"""

import argparse
import json
import pathlib
import sys

import modal

PQC = pathlib.Path(__file__).resolve().parent
VOLUME = "/mnt/halo"

app = modal.App("pqc-score")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": f"{VOLUME}/hf"})
    .add_local_file(PQC / "eval" / "generate.py", "/root/generate.py")
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)


@app.function(image=image, gpu="H100", timeout=3 * 60 * 60, retries=0, volumes={VOLUME: volume},
              secrets=[modal.Secret.from_name("huggingface-secret")])
def generate_remote(model_path, template, requests, batch_size):
    sys.path.insert(0, "/root")
    import generate

    volume.reload()
    return generate.generate(model_path, requests, template, batch_size)


def main():
    sys.path[:0] = [str(PQC / "eval"), str(PQC / "datagen")]
    import generate
    import run_eval
    import score

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--checkpoint", help="path on the halo-runs volume; omit for the untrained model")
    parser.add_argument("--data", help="jsonl of items; default: the exam, else the eval families")
    parser.add_argument("--effort", default="low", help="untrained model only")
    parser.add_argument("--seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--context", nargs="*", default=[], help="files appended to the system prompt (baselines)")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    items = score.load_items(args.data)
    jobs, requests = score.build_requests(items, args.seeds, args.effort, args.context)
    template = generate.TEMPLATE.read_text(encoding="utf-8") if args.checkpoint else None
    model = args.checkpoint or generate.BASE
    with modal.enable_output(), app.run():
        replies = generate_remote.remote(model, template, requests, args.batch_size)

    rows = score.build_rows(jobs, replies, "trained format" if args.checkpoint else args.effort)
    server = "transformers eager, Halo 1.3.0 image, 1x H100"
    score.write_report(args.out, model, server, rows, None)  # keep the answers even if execution fails
    run_eval.score(rows, items, "modal")
    summary = run_eval.summarise(rows)
    score.write_report(args.out, model, server, rows, summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
