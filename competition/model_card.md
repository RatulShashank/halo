---
license: apache-2.0
base_model: mistralai/Ministral-3-14B-Instruct-2512-BF16
base_model_relation: finetune
datasets: [pqc-migration-model/pqc-migration-data]
language: [en]
library_name: transformers
tags: [halo, white-circle-halo-competition, post-quantum-cryptography, ml-kem, ml-dsa, code, python]
---

# ministral3-pqc-1: post-quantum migration for Python code

Made for the **White Circle Halo Competition**, track `ft-mistral`, and **trained with
[Halo](https://github.com/whitecircle/halo)**.

Give it a Python module that uses the `cryptography` package. It reports the public-key code a quantum computer would
break, and rewrites the module with ML-KEM (FIPS 203), ML-DSA (FIPS 204) or hybrid HPKE. If the module is already
safe, it says so and leaves it alone.

| | |
|---|---|
| Writeup | [pqc-migration-writeup](https://huggingface.co/spaces/pqc-migration-model/pqc-migration-writeup) |
| Code | [RatulShashank/halo, branch `mistral`](https://github.com/RatulShashank/halo/tree/mistral), folder `pqc/` |
| Training data | [pqc-migration-model/pqc-migration-data](https://huggingface.co/datasets/pqc-migration-model/pqc-migration-data), `built2/train_v2.jsonl` |
| Base model | [mistralai/Ministral-3-14B-Instruct-2512-BF16](https://huggingface.co/mistralai/Ministral-3-14B-Instruct-2512-BF16) |
| Team lead | @RatulShashank |

## Results

On our exam of 215 modules from 18 scenarios that no training row uses. Each module has hidden tests that run the
new code. Every model answers each module three times (seeds 0, 1 and 2).

| Pass rate | Untrained | This model |
|---|---|---|
| **Whole exam** | 3.3% (21 of 645) | **78.6% (507 of 645)** |
| Modules that need migrating | 0% (0 of 501) | 72.5% (363 of 501) |
| Key agreement | 0% | 85.9% |
| Mixed (encrypt and sign) | 0% | 80.6% |
| Signature | 0% | 77.4% |
| Key transport | 0% | 59.0% |
| Safe modules, left alone | 14.6% (21 of 144) | 100% (144 of 144) |

The three scorings gave 167, 170 and 170 of 215. Run again from a clean copy in the public Halo image, with no network
and no token, seed 0 gave 167 of 215 (77.7%) in 19.8 minutes on one H100.

General ability, before and after training (greedy decoding, up to 3,072 tokens):

| Test | Untrained | This model |
|---|---|---|
| IFEval, prompt-level strict (541 prompts) | 66.2 | 66.9 |
| HumanEval+ (164 problems) | 84.8 | 76.2 |

Instruction following holds; coding falls by 8.6 points. General knowledge, math and tool use were not measured.

## How to use

It was trained with the release's own chat template, which this repository ships, and the system prompt below. The
calls are the ones our scorer makes. It needs about 30 GB of GPU memory in bf16.

```python
import torch
from transformers import AutoModelForImageTextToText, AutoTokenizer

repo = "pqc-migration-model/ministral3-pqc-1"
tokenizer = AutoTokenizer.from_pretrained(repo, padding_side="left")
model = AutoModelForImageTextToText.from_pretrained(
    repo, dtype=torch.bfloat16, device_map="cuda", attn_implementation="sdpa").eval()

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
asks again (up to twice) when the new code uses an undefined name or does not parse:

```bash
python pqc/eval/score.py --family ministral3 --model pqc-migration-model/ministral3-pqc-1 --seed 0 --tries 2 --disposable-container
```

That command runs model-written code, so run it only in a container you can throw away.

## Training

- **Data.** 2,201 chat rows: 1,871 migrations and 330 general chat rows from UltraChat. `openai/gpt-oss-120b`
  (Nebius Token Factory) wrote old-style modules from the team's scenarios and migrated them. A migration was kept
  only if its format was right, a static check passed and the scenario's behaviour tests passed in a sandbox. Answers
  that log a secret, reuse a nonce or check with `assert` were dropped. File SHA-256:
  `9c642fb5d259ec2977e5a2f89114fbe44e6b58c71ac6337d2c14a04e55901f7e`.
- **Recipe.** Halo 1.3.0 SFT with LoRA, rank 64 and alpha 128, on the language model's attention and MLP projections
  (the vision tower is untouched). 3 epochs, learning rate 1e-4 with a cosine schedule, 48 rows a step, up to 6,144
  tokens a row, seed 42, FSDP2 on 8x H100 (Modal). The adapter is merged into the base weights. Config:
  `competition/pqc-sft-ministral3-14b.yaml`.
- **Command.**
  `modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --family ministral3 --run-name pqc-ministral3-1`

## Limits

- **Suggestions to review, not a security guarantee.** Passing our tests does not show that the output works with
  other implementations, or that the design is sound. No cryptography expert has reviewed the reference solutions.
- **A fault in our tests.** Some modules write one data format and also read an older one, and their tests check only
  the older one. 11 of the 215 exam modules are affected (without them: 78.9%), and the same fault is in the training
  data. The model can drop reading of data the module writes today and still pass, so check that on any module with
  stored data. Modules that must keep reading old data pass 46 of 96 answers.
- **Key transport is the weakest skill** (59.0%): the model has to keep a hybrid key as a pair.
- **Our own exam.** The team wrote its scenarios; its 215 modules come from 18 scenarios, so they are not 215
  independent tests. Ministral was chosen over gpt-oss-20b after both were scored on it.
- Python and `cryptography` only. Not tested on other libraries or languages.

## License and materials

Apache-2.0, as the base model. Data generated with `openai/gpt-oss-120b` (Apache-2.0); general chat rows from
`HuggingFaceH4/ultrachat_200k` (MIT); `cryptography` 50.0.1; Halo 1.3.0.
