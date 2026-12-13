---
license: apache-2.0
base_model: openai/gpt-oss-20b
base_model_relation: finetune
datasets: [pqc-migration-model/pqc-migration-data]
language: [en]
library_name: transformers
pipeline_tag: text-generation
tags: [halo, white-circle-halo-competition, post-quantum-cryptography, ml-kem, ml-dsa, code, python]
---

# gptoss-20b-pqc-run3-3ep: post-quantum migration for Python code

Made for the **White Circle Halo Competition**, track `ft-gpt-oss`, and **trained with
[Halo](https://github.com/whitecircle/halo)**.

Give it a Python module that uses the `cryptography` package. It reports the public-key code a quantum computer would
break, and rewrites the module with ML-KEM (FIPS 203), ML-DSA (FIPS 204) or hybrid HPKE. If the module is already
safe, it says so and leaves it alone.

The team's main entry is [ministral3-pqc-1](https://huggingface.co/pqc-migration-model/ministral3-pqc-1), trained on
the same data: it scores higher on the exam and keeps its instruction following, which this model loses (see Limits).

| | |
|---|---|
| Writeup | [pqc-gptoss-writeup](https://huggingface.co/spaces/pqc-migration-model/pqc-gptoss-writeup) |
| Code | [RatulShashank/halo, branch `gpt-oss`](https://github.com/RatulShashank/halo/tree/gpt-oss), folder `pqc/` |
| Training data | [pqc-migration-model/pqc-migration-data](https://huggingface.co/datasets/pqc-migration-model/pqc-migration-data), `built2/train_v2.jsonl` |
| Base model | [openai/gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b) |
| Team lead | @RatulShashank |

## Results

On our exam of 215 modules from 18 scenarios that no training row uses. Each module has hidden tests that run the
new code. Every model answers each module three times (seeds 0, 1 and 2). The untrained model ran through
OpenRouter at low reasoning effort, this model on one H100.

| Pass rate | Untrained | Untrained, API reference in the prompt | This model |
|---|---|---|---|
| **Whole exam** | 12.7% (82 of 645) | 56.3% (363 of 645) | **73.0% (471 of 645)** |
| Modules that need migrating | 0% | 44.1% | 65.3% (327 of 501) |
| Key agreement | 0% | 35.9% | 80.8% |
| Signature | 0% | 66.7% | 80.4% |
| Mixed (encrypt and sign) | 0% | 34.7% | 75.0% |
| Key transport | 0% | 30.6% | 41.0% |
| Safe modules, left alone | 56.9% | 98.6% | 100% (144 of 144) |

The three scorings gave 160, 154 and 157 of 215. The middle column had the API reference and our rules in its prompt,
at medium reasoning effort; this model gets neither. Run again from a clean copy in the public Halo image, with no
network and no token, seed 0 gave 156 of 215 (72.6%) in 42.6 minutes on one H100.

General ability, before and after training (greedy decoding, up to 3,072 tokens):

| Test | Untrained (low effort) | This model |
|---|---|---|
| IFEval, prompt-level strict (541 prompts) | 74.3 | 40.9 |
| HumanEval+ (164 problems) | 84.8 | 75.0 |

## How to use

The repository ships the chat template it was trained with (Halo's `gpt-oss-multiturn.jinja`). Its generation prompt
opens an empty reasoning channel and then the final one, so the reply is the answer itself, with no reasoning. Load it
with eager attention, as our scorer does. The weights are bf16 (about 42 GB): use an 80 GB GPU.

```python
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

repo = "pqc-migration-model/gptoss-20b-pqc-run3-3ep"
tokenizer = AutoTokenizer.from_pretrained(repo, padding_side="left")
model = AutoModelForCausalLM.from_pretrained(
    repo, dtype=torch.bfloat16, device_map="cuda", attn_implementation="eager").eval()
model.config.output_router_logits = False  # saved on by training; not wanted at generation

SYSTEM = """You are a post-quantum migration assistant for Python code that uses the `cryptography` package.
Decide whether the module needs migration. Answer with one json code block
{"decision": "migrate"|"no_change", "findings": [{"line": int, "primitive": str, "role": str,
  "quantum_vulnerable": bool, "replacement": str}], "notes": str}
then, only if migrating, one python code block with the full migrated module.
"role" is one of: key_transport, key_agreement, signature, symmetric, hash, kdf, random."""

module = open("my_module.py").read()
contract = "seal(record: bytes) -> bytes; open_sealed(blob: bytes) -> bytes"  # public functions to keep
user = f"Interface contract (keep these functions): {contract}\n```python\n{module}```"

prompt = tokenizer.apply_chat_template(
    [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
    tokenize=False, add_generation_prompt=True)
inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False).to("cuda")
with torch.inference_mode():
    out = model.generate(**inputs, max_new_tokens=6144, do_sample=True, temperature=0.7, top_p=0.95)
print(tokenizer.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True))
```

The reply is a `json` block with the decision and findings, then, when migrating, a `python` block with the whole new
module. The exam's numbers come from `pqc/eval/score.py` in the code repository, which also checks the answer and
asks again (up to twice) when the new code uses an undefined name or does not parse. Without that retry the result is
70.2%.

```bash
python pqc/eval/score.py --model pqc-migration-model/gptoss-20b-pqc-run3-3ep --seed 0 --tries 2 --disposable-container
```

That command runs model-written code, so run it only in a container you can throw away.

## Training

- **Data.** 2,201 chat rows: 1,871 migrations and 330 general chat rows from UltraChat. `openai/gpt-oss-120b`
  (Nebius Token Factory) wrote old-style modules from the team's scenarios and migrated them. A migration was kept
  only if its format was right, a static check passed and the scenario's behaviour tests passed in a sandbox. Answers
  that log a secret, reuse a nonce or check with `assert` were dropped. File SHA-256:
  `9c642fb5d259ec2977e5a2f89114fbe44e6b58c71ac6337d2c14a04e55901f7e`.
- **Recipe.** Halo 1.3.0 SFT with LoRA, rank 64 and alpha 128, on attention and on the experts (Halo's grouped expert
  adapters), 8-way expert parallelism on 8x H100 (Modal). 3 epochs, learning rate 1e-4 with a cosine schedule, packed
  rows of up to 6,144 tokens, seed 42. Attention sinks are neutralised for SFT. The adapters are merged into the
  weights (checkpoint 138). Config: `competition/pqc-sft.yaml`.
- **Command.**
  `modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --run-name pqc-gptoss-20b-full3-3ep --epochs 3`

## Limits

- **General ability drops.** IFEval prompt-level strict falls from 74.3 to 40.9, and HumanEval+ from 84.8 to 75.0.
  On IFEval, 44 of 541 answers ran out of tokens. Use this model for the migration task only.
- **Suggestions to review, not a security guarantee.** Passing our tests does not show that the output works with
  other implementations, or that the design is sound. No cryptography expert has reviewed the reference solutions.
- **A fault in our tests.** Some modules write one data format and also read an older one, and their tests check only
  the older one. 11 of the 215 exam modules are affected (without them: 73.2%), and the same fault is in the training
  data. The model can drop reading of data the module writes today and still pass, so check that on any module with
  stored data.
- **Key transport is the weakest skill** (41.0%): the model has to keep a hybrid key as a pair.
- **Our own exam.** The team wrote its scenarios; its 215 modules come from 18 scenarios, so they are not 215
  independent tests.
- Python and `cryptography` only. Not tested on other libraries or languages.

## License and materials

Apache-2.0, as the base model. Data generated with `openai/gpt-oss-120b` (Apache-2.0); general chat rows from
`HuggingFaceH4/ultrachat_200k` (MIT); `cryptography` 50.0.1; Halo 1.3.0.
