"""How each model family is trained, asked and read, so the same exam can score any of them.

`gptoss` is the submitted family and keeps its own chat template and answer format. The others train and run with
the chat template the release ships (`native`), and a reply ends at the model's own stop tokens.
"""

import dataclasses
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


@dataclasses.dataclass(frozen=True)
class Profile:
    key: str
    base: str
    loader: str  # transformers class that loads a merged checkpoint
    attention: str  # attention implementation for generation
    batch_size: int
    config: str  # training config in competition/
    gpu: str  # Modal GPU spec for training
    nproc: int
    train_args: tuple = ()
    native: bool = True  # the release's own chat template, for training and for scoring
    merge: bool = False  # the run saves an adapter that must be merged before scoring
    prompt_tail: str = ""  # ends the template's generation prompt but not a training row, so it is cut from the prompt
    notes: str = ""

    @property
    def config_path(self):
        return ROOT / "competition" / self.config


GPTOSS = Profile(
    key="gptoss", base="openai/gpt-oss-20b", loader="AutoModelForCausalLM", attention="eager", batch_size=32,
    config="pqc-sft.yaml", gpu="H100:8", nproc=8, train_args=("--attn_implementation=flash_attention_3",),
    native=False, notes="the submitted model; sinks neutralised in training, so generation stays on eager")

MINISTRAL3 = Profile(
    key="ministral3", base="mistralai/Ministral-3-14B-Instruct-2512-BF16", loader="AutoModelForImageTextToText",
    attention="sdpa", batch_size=16, config="pqc-sft-ministral3-14b.yaml", gpu="H100:8", nproc=8,
    train_args=("--attn_implementation=flash_attention_3",), merge=True,
    notes="dense, LoRA under FSDP2; the vision tower loads but gets no gradient")

GEMMA4 = Profile(
    key="gemma4", base="google/gemma-4-26B-A4B-it", loader="AutoModelForCausalLM", attention="sdpa", batch_size=8,
    config="pqc-sft-gemma4-26b.yaml", gpu="H100:8", nproc=8, train_args=("--attn_implementation=sdpa",), merge=True,
    prompt_tail="<|channel>thought\n<channel|>",
    notes="MoE; attention-only LoRA, no expert parallelism; memory on 80 GB cards is unmeasured")

PROFILES = {p.key: p for p in (GPTOSS, MINISTRAL3, GEMMA4)}


def get(key):
    try:
        return PROFILES[key]
    except KeyError:
        raise SystemExit(f"unknown model family '{key}': choose from {', '.join(PROFILES)}") from None


def for_model(model):
    """The profile whose release `model` is, or None for a checkpoint path (the caller says which family it is)."""
    return next((p for p in PROFILES.values() if p.base == model), None)
