---
license: apache-2.0
base_model: openai/gpt-oss-20b
datasets: [pqc-migration-model/pqc-migration-data]
tags: [halo, post-quantum-cryptography, code]
---

# gpt-oss-20b-pqc-migration

Made for the **White Circle Halo Competition** and **trained with [Halo](https://github.com/whitecircle/halo)**.

Takes a Python module that uses `cryptography`, reports quantum-vulnerable public-key code and rewrites it with
ML-KEM, ML-DSA or hybrid HPKE, or answers that no change is needed. LoRA SFT, merged into the base weights.

**Ask it in the training format:** apply Halo's `jinja-templates/gpt-oss/gpt-oss-multiturn.jinja`, with the system
prompt in `pqc/datagen/prompts/student.txt`. Attention sinks are neutralised, as Halo's SFT does for gpt-oss.

## Results

[Table from the writeup.]

## Limits

A suggestion to be reviewed, not a security guarantee: passing tests does not show interoperability, and no
cryptography expert has reviewed the reference solutions. Python and `cryptography` only.
