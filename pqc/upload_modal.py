"""Copies a trained model from the `halo-runs` volume to a private Hugging Face repo, from a Modal CPU job.

usage: modal run pqc/upload_modal.py --checkpoint pqc-gptoss-20b-full3-3ep/checkpoint-138 --repo pqc-migration-model/NAME

Only the files a reader of the model needs are sent; resume and optimizer state stay on the volume.
"""

import modal

VOLUME = "/mnt/halo"
KEEP = ["*.safetensors", "model.safetensors.index.json", "config.json", "generation_config.json", "tokenizer*",
        "chat_template.jinja", "README.md"]

app = modal.App("pqc-upload")
image = modal.Image.debian_slim(python_version="3.12").pip_install("huggingface_hub")
volume = modal.Volume.from_name("halo-runs", version=2)


@app.function(image=image, cpu=4, memory=16384, timeout=2 * 60 * 60, volumes={VOLUME: volume},
              secrets=[modal.Secret.from_name("huggingface-secret")])
def upload_remote(checkpoint, repo):
    import os
    import pathlib

    from huggingface_hub import HfApi

    volume.reload()
    folder = pathlib.Path(VOLUME) / "checkpoints" / checkpoint
    api = HfApi(token=os.environ["HF_TOKEN"])
    api.create_repo(repo, repo_type="model", private=True, exist_ok=True)
    api.upload_folder(repo_id=repo, repo_type="model", folder_path=str(folder), allow_patterns=KEEP,
                      commit_message=f"{checkpoint} from the Halo run volume")
    return sorted(f for f in api.list_repo_files(repo) if not f.startswith("."))


@app.local_entrypoint()
def main(checkpoint: str, repo: str):
    print(upload_remote.remote(checkpoint, repo))
