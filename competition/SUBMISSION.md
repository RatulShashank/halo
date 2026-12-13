# Submission

<!-- One page at most. This file says in words what submission.yaml says in fields, so keep the two in step:
update this file in the same commit as the manifest, and state no number here that the manifest does not hold. -->

## Track

- Track: ft-mistral
- Model: mistralai/Ministral-3-14B-Instruct-2512-BF16
- Best-use tracks: modal, nebius, openrouter
- Team lead: @RatulShashank (Ratul Shashank)
- Branch of the public fork that holds the final code: mistral

## What changed and why

We post-train Ministral 3 14B with Halo's SFT (LoRA on the language model, merged) so that it moves Python code that
uses `cryptography` from quantum-vulnerable public-key algorithms to ML-KEM, ML-DSA or hybrid HPKE, and leaves safe
code unchanged. Training data is written per scenario by an open-weights model and kept only when the migrated module
passes that scenario's behaviour tests in a sandbox. Halo's training code is unchanged; the project is in `pqc/` and
the config is `competition/pqc-sft-ministral3-14b.yaml`.

## Result

Pass rate on the exam, 215 modules from 18 scenarios never trained on, three scorings a side: **3.3% untrained, 78.6%
trained** (77.7, 79.1 and 79.1). A module passes only if its hidden behaviour tests pass. Judged on code alone,
ignoring the answer format, the untrained model reaches 12.2%. Conditions are in `submission.yaml`.

On public general tests, instruction following holds (IFEval prompt-level strict 66.2 to 66.9) and coding falls
(HumanEval+ 84.8 to 76.2).

## How to reproduce

```bash
# quick check: 24 fixed exam modules, one in every nine
python pqc/eval/score.py --family ministral3 --model pqc-migration-model/ministral3-pqc-1 --seed 0 --sample 24 --tries 2 --disposable-container

# the reported result: all 215 modules, with --seed 0, 1 and 2
python pqc/eval/score.py --family ministral3 --model pqc-migration-model/ministral3-pqc-1 --seed 0 --tries 2 --disposable-container
```

One H100 in the public Halo image `hopper-1.3.0`, from this branch. For the untrained model use
`--model mistralai/Ministral-3-14B-Instruct-2512-BF16`. Both run code the model wrote, so use a container you can
throw away.

## What it builds on

- [mistralai/Ministral-3-14B-Instruct-2512-BF16](https://huggingface.co/mistralai/Ministral-3-14B-Instruct-2512-BF16), the base model (Apache-2.0).
- [openai/gpt-oss-120b](https://huggingface.co/openai/gpt-oss-120b), which wrote training modules and answers.
- [pyca/cryptography](https://cryptography.io) 50.0.1.
- Not the first fine-tune for this task: see arXiv 2606.07341. We use none of its data or method.

## Limits

- General knowledge, math and tool use were not measured.
- 11 of the 215 exam modules check an older data format instead of the module's current one, and some training rows
  teach the same mistake.
- Passing our tests does not show that the output works with other implementations, and no cryptography expert has
  reviewed the reference solutions.
- Python and the `cryptography` package only.

## Acknowledgment

<!-- Filled once per participant, after reading the Competition Terms and the README of this branch. -->

- Rules read and accepted by: @RatulShashank, 2026-12-07
- Rules read and accepted by: @sarthakjain29, 2026-12-13
- Rules read and accepted by: @Raveesh1007, 2026-12-13
- Rules read and accepted by: @Mrx-Sachin, 2026-12-13
