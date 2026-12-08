"""Batched generation with the released or a trained gpt-oss model, on one GPU, with transformers.

The released model is asked with its own chat template and a reasoning effort; a trained model with the
chat template it was trained on.
"""

import pathlib

BASE = "openai/gpt-oss-20b"
TEMPLATE = pathlib.Path(__file__).resolve().parent.parent.parent / "jinja-templates" / "gpt-oss" / "gpt-oss-multiturn.jinja"
FINAL = "<|channel|>final<|message|>"
MAX_NEW_TOKENS = 6144


def parse_reply(text, trained):
    """(answer, finish) from the decoded completion; the released model's answer is its final channel."""
    finish = "stop" if "<|return|>" in text else "length"
    text = text.split("<|return|>")[0]
    if not trained:
        text = text.split(FINAL)[-1] if FINAL in text else ""
    return text, finish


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


def generate(model_path, requests, template=None, batch_size=32):
    """requests: [{messages, seed, effort}]. template: the training chat template, None for the released model.

    Returns one {answer, finish} each, in order. Rows are batched by length so little of a batch is padding.
    """
    import torch

    tokenizer, model = load(model_path, template is not None)

    def prompt(request):
        options = {"chat_template": template} if template else {"reasoning_effort": request["effort"]}
        return tokenizer.apply_chat_template(request["messages"], tokenize=False, add_generation_prompt=True, **options)

    prompts = [prompt(r) for r in requests]
    order = sorted(range(len(requests)), key=lambda i: (requests[i]["seed"], len(prompts[i])))
    replies = [None] * len(requests)
    for start in range(0, len(order), batch_size):
        batch = order[start:start + batch_size]
        torch.manual_seed(requests[batch[0]]["seed"] * 100_000 + start)
        inputs = tokenizer([prompts[i] for i in batch], return_tensors="pt", padding=True,
                           add_special_tokens=False).to("cuda")
        with torch.inference_mode():
            output = model.generate(**inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=True, temperature=0.7,
                                    top_p=0.95, pad_token_id=tokenizer.pad_token_id)
        for i, row in zip(batch, output[:, inputs["input_ids"].shape[1]:]):
            answer, finish = parse_reply(tokenizer.decode(row, skip_special_tokens=False), template is not None)
            replies[i] = {"answer": answer, "finish": finish}
        print(f"{min(start + batch_size, len(order))}/{len(order)}", flush=True)
    return replies
