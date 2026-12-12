"""Batched generation with the released or a trained gpt-oss model, on one GPU, with transformers.

The released model is asked with its own chat template and a reasoning effort; a trained model with the
chat template it was trained on.
"""

import pathlib

import lint
import profiles

BASE = profiles.GPTOSS.base
TEMPLATE = pathlib.Path(__file__).resolve().parent.parent.parent / "jinja-templates" / "gpt-oss" / "gpt-oss-multiturn.jinja"
FINAL = "<|channel|>final<|message|>"
MAX_NEW_TOKENS = 6144
TEMPERATURE = 0.7
RETRY_SEED = 50_000  # added to the seed of each new try, so it draws a different answer


def parse_reply(text, trained):
    """(answer, finish) from the decoded completion; the released model's answer is its final channel."""
    finish = "stop" if "<|return|>" in text else "length"
    text = text.split("<|return|>")[0]
    if not trained:
        text = text.split(FINAL)[-1] if FINAL in text else ""
    return text, finish


def in_batches(order, size, run, out_of_memory, release=lambda: None):
    """Calls run(batch, start) over `order`. A batch that does not fit is halved and retried, and later batches stay
    that size."""
    start = 0
    while start < len(order):
        batch = order[start:start + size]
        try:
            run(batch, start)
        except out_of_memory:
            if size == 1:
                raise
            size //= 2
            print(f"out of memory: batch size is now {size}", flush=True)
        else:
            start += len(batch)
            print(f"{start}/{len(order)}", flush=True)
            continue
        release()  # outside the handler, where the failed batch's tensors are no longer referenced


def retry_slips(replies, sample, tries):
    """Asks again, up to `tries` times, where lint finds a slip. The first clean answer replaces the slipped one,
    which stays in `first`; with no clean answer the original stands. sample(indices, attempt) returns {index: reply}.
    """
    for attempt in range(1, tries + 1):
        slipped = [i for i, reply in enumerate(replies) if lint.slip(reply["answer"])]
        if not slipped:
            break
        print(f"try {attempt}: {len(slipped)} answers with slips", flush=True)
        for i, reply in sample(slipped, attempt).items():
            if not lint.slip(reply["answer"]):
                replies[i] = reply | {"first": replies[i]["answer"], "tries": attempt + 1}
    return replies


def stop_ids(model):
    """The token ids that end a reply, from the model's own generation config."""
    ids = model.generation_config.eos_token_id
    return set(ids if isinstance(ids, list) else [ids])


def parse_native(ids, stops, decode):
    """(answer, finish) from the generated ids of a model that stops on its own tokens."""
    cut = next((k for k, token in enumerate(ids) if token in stops), None)
    return decode(ids if cut is None else ids[:cut]), "length" if cut is None else "stop"


def load(model_path, trained, profile=profiles.GPTOSS):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer, Mxfp4Config

    tokenizer = AutoTokenizer.from_pretrained(model_path, padding_side="left")
    if profile.native:  # these run on SDPA, whose cuDNN backend faults on some Hopper cards
        from halo.models.attention.backend_setup import ensure_cudnn_sdpa_off_on_affected_hopper  # noqa: PLC0415

        ensure_cudnn_sdpa_off_on_affected_hopper()
        model = getattr(transformers, profile.loader).from_pretrained(
            model_path, dtype=torch.bfloat16, device_map="cuda", attn_implementation=profile.attention).eval()
        return tokenizer, model
    # The release ships MXFP4 experts; a trained checkpoint is already bf16.
    extra = {} if trained else {"quantization_config": Mxfp4Config(dequantize=True)}
    # eager keeps whatever attention sinks the checkpoint holds, live or neutralized
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.bfloat16, device_map="cuda", attn_implementation="eager", **extra).eval()
    model.config.output_router_logits = False  # saved by training; its loss breaks batched generation
    return tokenizer, model


def generate(model_path, requests, template=None, batch_size=32, temperature=TEMPERATURE, tries=0, first=None,
             profile=profiles.GPTOSS, max_new_tokens=MAX_NEW_TOKENS):
    """requests: [{messages, seed, effort}]. template: the training chat template, None for the released model.

    Returns one {answer, finish} each, in order. Rows are batched by length so little of a batch is padding.
    tries: how often an answer with a slip is asked again (lint.py).
    first: saved replies to these requests; only the new tries are then generated.
    profile: the model family (profiles.py). A native profile has no `template`: the release's own is used.
    temperature: 0 decodes greedily. max_new_tokens: the longest reply.
    """
    import torch

    tokenizer, model = load(model_path, template is not None, profile)
    stops = stop_ids(model) if profile.native else None

    def prompt(request):
        if profile.native:
            asked = tokenizer.apply_chat_template(request["messages"], tokenize=False, add_generation_prompt=True)
            return asked.removesuffix(profile.prompt_tail) if profile.prompt_tail else asked
        options = {"chat_template": template} if template else {"reasoning_effort": request["effort"]}
        return tokenizer.apply_chat_template(request["messages"], tokenize=False, add_generation_prompt=True, **options)

    prompts = [prompt(r) for r in requests]

    def sample(indices, attempt=0):
        replies = {}

        def run(batch, start):
            torch.manual_seed(requests[batch[0]]["seed"] * 100_000 + start + attempt * RETRY_SEED)
            inputs = tokenizer([prompts[i] for i in batch], return_tensors="pt", padding=True,
                               add_special_tokens=False).to("cuda")
            with torch.inference_mode():
                drawn = {"do_sample": True, "temperature": temperature, "top_p": 0.95} if temperature > 0 else {"do_sample": False}
                output = model.generate(**inputs, max_new_tokens=max_new_tokens, **drawn,
                                        pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id)
            for i, row in zip(batch, output[:, inputs["input_ids"].shape[1]:]):
                if profile.native:
                    answer, finish = parse_native(
                        row.tolist(), stops, lambda ids: tokenizer.decode(ids, skip_special_tokens=True))
                else:
                    answer, finish = parse_reply(tokenizer.decode(row, skip_special_tokens=False), template is not None)
                replies[i] = {"answer": answer, "finish": finish}

        order = sorted(indices, key=lambda i: (requests[i]["seed"], len(prompts[i])))
        in_batches(order, batch_size, run, torch.cuda.OutOfMemoryError, torch.cuda.empty_cache)
        return replies

    if first is None:
        drawn = sample(range(len(requests)))
        first = [drawn[i] for i in range(len(requests))]
    return retry_slips(first, sample, tries)
