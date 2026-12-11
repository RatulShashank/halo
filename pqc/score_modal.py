"""Scores a model on one Modal H100 with the public Halo image. Generated code runs in the sandbox, not on the GPU.

usage: python pqc/score_modal.py --out results/base.json                      untrained model, its own format
       python pqc/score_modal.py --checkpoint /mnt/halo/checkpoints/RUN/checkpoint-N --out results/RUN.json

A checkpoint is a merged model on the `halo-runs` volume. It is asked in the format it was trained on
(the training chat template); the untrained model gets its native template with a reasoning effort.
Generation and items are the ones eval/score.py uses; only the place the code runs differs.

The job runs detached and saves its replies on the volume as scores/<name of --out>.json, so a dropped connection
loses nothing: rerun the same command with --collect to grade the saved replies.
"""

import argparse
import json
import pathlib
import sys
import time

import modal

PQC = pathlib.Path(__file__).resolve().parent
VOLUME = "/mnt/halo"

app = modal.App("pqc-score")
image = (
    modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0")
    .entrypoint([])
    .env({"PYTHONPATH": "/workspace", "HF_HOME": f"{VOLUME}/hf"})
    .add_local_file(PQC / "eval" / "generate.py", "/root/generate.py")
    .add_local_file(PQC / "eval" / "lint.py", "/root/lint.py")
    .add_local_file(PQC / "eval" / "profiles.py", "/root/profiles.py")
)
volume = modal.Volume.from_name("halo-runs", create_if_missing=True, version=2)


@app.function(image=image, gpu="H100", timeout=3 * 60 * 60, retries=0, volumes={VOLUME: volume},
              secrets=[modal.Secret.from_name("huggingface-secret")])
def generate_remote(model_path, template, requests, batch_size, name, temperature, tries, first=None,
                    family="gptoss", guard_hopper_cudnn=False):
    sys.path.insert(0, "/root")
    import generate
    import profiles

    if guard_hopper_cudnn:
        import torch  # noqa: PLC0415 - only available in the GPU image
        from halo.models.attention.backend_setup import ensure_cudnn_sdpa_off_on_affected_hopper  # noqa: PLC0415

        ensure_cudnn_sdpa_off_on_affected_hopper()
        if torch.backends.cuda.cudnn_sdp_enabled():
            raise RuntimeError("The requested Hopper guard did not disable cuDNN SDPA")
        print("Verified Hopper guard: cuDNN SDPA is disabled", flush=True)

    volume.reload()
    replies = generate.generate(model_path, requests, template, batch_size, temperature, tries, first,
                                profiles.get(family))
    saved = pathlib.Path(VOLUME) / "scores" / f"{name}.json"
    saved.parent.mkdir(exist_ok=True)
    saved.write_text(json.dumps(replies), encoding="utf-8")
    volume.commit()
    return replies


def wait_for(call):
    """The replies of a spawned call; a lost connection is waited out, as the job itself keeps running."""
    while True:
        try:
            return call.get(timeout=60)
        except (modal.exception.TimeoutError, modal.exception.ConnectionError, TimeoutError, OSError):
            time.sleep(10)


def main():
    sys.path[:0] = [str(PQC / "eval"), str(PQC / "datagen")]
    import generate
    import profiles
    import run_eval
    import score

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--family", default="gptoss", help="model family (profiles.py); the submitted one is gptoss")
    parser.add_argument("--checkpoint", help="path on the halo-runs volume; omit for the untrained model")
    parser.add_argument("--data", help="jsonl of items; default: the exam, else the eval families")
    parser.add_argument("--effort", default="low", help="untrained model only")
    parser.add_argument("--seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--batch-size", type=int, default=0, help="0: the family's own default")
    parser.add_argument("--context", nargs="*", default=[], help="files appended to the system prompt")
    parser.add_argument("--temperature", type=float, default=generate.TEMPERATURE)
    parser.add_argument("--tries", type=int, default=0, help="new tries for an answer with a slip (lint.py)")
    parser.add_argument("--guard-hopper-cudnn", action="store_true",
                        help="apply the Halo Hopper guard before generating answers")
    parser.add_argument("--collect", action="store_true", help="grade the replies a detached job saved on the volume")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    items = score.load_items(args.data)
    jobs, requests = score.build_requests(items, args.seeds, args.effort, args.context)
    profile = profiles.get(args.family)
    template = generate.TEMPLATE.read_text(encoding="utf-8") if args.checkpoint and not profile.native else None
    model = args.checkpoint or profile.base
    name = pathlib.Path(args.out).stem
    if args.collect:
        replies = json.loads(b"".join(volume.read_file(f"scores/{name}.json")))
    else:
        with modal.enable_output(), app.run(detach=True):
            batch_size = args.batch_size or profile.batch_size
            call = generate_remote.spawn(model, template, requests, batch_size, name, args.temperature, args.tries,
                                         None, args.family, guard_hopper_cudnn=args.guard_hopper_cudnn)
            replies = wait_for(call)

    rows = score.build_rows(jobs, replies, "trained format" if args.checkpoint else args.effort)
    server = "transformers eager, Halo 1.3.0 image, 1x H100"
    if args.guard_hopper_cudnn:
        server = f"transformers {profile.attention}, Hopper cuDNN guard, Halo 1.3.0 image, 1x H100"
    score.write_report(args.out, model, server, rows, None)  # keep the answers even if execution fails
    run_eval.score(rows, items, "modal")
    summary = run_eval.summarise(rows)
    score.write_report(args.out, model, server, rows, summary)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
