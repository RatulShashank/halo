# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-gpt-oss
- Model: openai/gpt-oss-20b
- Category (optimization tracks): <!-- data-processing | tokenization | sft-step-time | async-rl | weight-sync | other -->
- Reference row (optimization tracks): <!-- the row ID, the same value as extra.reference_row in submission.yaml -->
- Best-use tracks: <!-- modal, baseten, nebius, openrouter, firecrawl, lovable, white-circle, or none -->
- Team lead: @RatulShashank
- Branch of the public fork that holds the final code: work

## What changed and why

We post-train gpt-oss-20b with Halo's SFT (LoRA on attention and on the experts, 8-way expert parallelism) to move
Python code that uses `cryptography` from quantum-vulnerable public-key algorithms to ML-KEM, ML-DSA or hybrid HPKE,
and to leave safe code unchanged. Training data is generated per scenario by an open-weights model and kept only when
the migrated module passes that scenario's behaviour tests in a sandbox. Halo's own code is not modified; the project
is in `pqc/` and the training config is `competition/pqc-sft.yaml`.

## Result

<!-- The headline number without and with your change, the unit, and the conditions that fix it: GPU type and
count, model, sequence length, batch size, seed, repeats. Then one line per measured point, slowdowns included. -->

## How to reproduce

```bash
# the one command from run.command in submission.yaml
```

<!-- GPUs it needs, the GPU type you measured on, and how many minutes it takes. -->

## What it builds on

- [openai/gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b), the base model.
- [openai/gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b), which wrote training modules and answers.
- [pyca/cryptography](https://cryptography.io) 50.0.1.
- Not the first fine-tune for this task: see arXiv 2606.07341. We use none of its data or method.

## Limits

<!-- Where it does not help, what it costs, what you did not test. -->

- Passing our tests does not show that the output works with other systems or implementations.
- The reference solutions have not been reviewed by a cryptography expert.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @RatulShashank, 2026-12-07
