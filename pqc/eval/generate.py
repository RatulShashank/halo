"""Batched generation with the released or a trained gpt-oss model, on one GPU, with transformers.

The released model is asked with its own chat template and a reasoning effort; a trained model with the
chat template it was trained on.
"""

import pathlib

import lint

BASE = "openai/gpt-oss-20b"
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


def load(model_path, trained):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, Mxfp4Config

    tokenizer = AutoTokenizer.from_pretrained(model_path, padding_side="left")
    # The release ships MXFP4 experts; a trained checkpoint is already bf16.
    extra = {} if trained else {"quantization_config": Mxfp4Config(dequantize=True)}
    # eager keeps whatever attention sinks the checkpoint holds, live or neutralized
    model = AutoModelForCausalLM.from_pretrained(
        model_path, dtype=torch.bfloat16, device_map="cuda", attn_implementation="eager", **extra).eval()
    model.config.output_router_logits = False  # saved by training; its loss breaks batched generation
    return tokenizer, model


def generate(model_path, requests, template=None, batch_size=32, temperature=TEMPERATURE, tries=0):
    """requests: [{messages, seed, effort}]. template: the training chat template, None for the released model.

    Returns one {answer, finish} each, in order. Rows are batched by length so little of a batch is padding.
    tries: how often an answer with a slip is asked again (lint.py).
    """
    import torch

    tokenizer, model = load(model_path, template is not None)

    def prompt(request):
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
                output = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=True,
                                        temperature=temperature, top_p=0.95, pad_token_id=tokenizer.pad_token_id)
            for i, row in zip(batch, output[:, inputs["input_ids"].shape[1]:]):
                answer, finish = parse_reply(tokenizer.decode(row, skip_special_tokens=False), template is not None)
                replies[i] = {"answer": answer, "finish": finish}

        order = sorted(indices, key=lambda i: (requests[i]["seed"], len(prompts[i])))
        in_batches(order, batch_size, run, torch.cuda.OutOfMemoryError, torch.cuda.empty_cache)
        return replies

    first = sample(range(len(requests)))
    return retry_slips([first[i] for i in range(len(requests))], sample, tries)
