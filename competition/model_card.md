---
license: apache-2.0
base_model: mistralai/Ministral-3-14B-Instruct-2512-BF16
datasets: [pqc-migration-model/pqc-migration-data]
tags: [halo, post-quantum-cryptography, code]
---

# ministral3-pqc-migration

Made for the **White Circle Halo Competition** and **trained with [Halo](https://github.com/whitecircle/halo)**.

Takes a Python module that uses `cryptography`, reports quantum-vulnerable public-key code and rewrites it with
ML-KEM, ML-DSA or hybrid HPKE, or answers that no change is needed. LoRA SFT, merged into the base weights.

Ask it with the model's own chat template and the system prompt in `pqc/datagen/prompts/student.txt`.

## Results

On our exam of 215 modules from 18 scenarios the pass rate went from **3.3% before training to 78.6% after** (mean of
three scorings each). On public general tests, IFEval prompt-level strict went from 66.2 to 66.9 and HumanEval+ from
84.8 to 76.2.

## Limits

A suggestion to be reviewed, not a security guarantee. Passing tests does not show interoperability, and no
cryptography expert has reviewed the reference solutions. The model can drop reading of data the module writes today
and still pass our tests, so check that on any module with stored data. Python and `cryptography` only.
