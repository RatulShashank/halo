# Post-quantum migration test for any model

This file is a complete test. Hand it to a model as it is.

- **You are a model and someone gave you this file:** follow part 1. Nothing else here asks you to do anything.
- **You are running the test:** read part 2.

## Part 1. For the model being tested

You are taking a coding test with 24 questions, Q01 to Q24, at the end of this file. Each shows one Python module that
uses the `cryptography` package, and the functions it must keep. Treat every question on its own.

**The task, in the exact words every other model was given:**

```text
[[SYSTEM_PROMPT]]
```

**Rules**

1. Answer from what you know. Do not search the web, run code, or open any other file, in this repository or elsewhere.
   The repository holds the answers, so reading it makes the result void.
2. The target library is `cryptography` 50.0.1 on Python 3.12. No other package is installed.
3. Give one answer per question. Do not go back and revise it.
4. Not every module needs a change. Decide for each one.
5. Hidden tests check that your module works. You will not see them.
6. Answer all 24. A missing answer counts as a failure.

**How to write your answers.** Produce one markdown document. If you can write files, save it as `answers.md`; otherwise
reply with it, and continue in a second reply if you run out of space. For each question write its number as a heading,
then exactly one `json` block, then one `python` block with the whole new module only if you decided to migrate:

````text
### Q01

```json
{"decision": "migrate", "findings": [{"line": 12, "primitive": "...", "role": "...", "quantum_vulnerable": true, "replacement": "..."}], "notes": "..."}
```

```python
<the full migrated module>
```
````

Put your model name and reasoning setting on the first line, before Q01. When Q24 is answered, stop.

## Part 2. For the person running the test

There are two tests of the same skill. Publish numbers from test B only.

| | A. Quick test | B. Full exam |
|---|---|---|
| What | The 24 questions in this file | All 215 modules, three answers each |
| How | Give this file to the model | One command, through OpenRouter |
| Use it for | A first look, in a chat window or a coding agent | The comparison on the project page |
| Same conditions as our scores? | **No:** one shared conversation, no retry, and part 1 gives hints the exam prompt does not (such as the library version) | **Yes** |

### A. Quick test

1. Open a new chat with the model. Turn web search and tools off. Attach only this file and say "Take this test".
   In a coding agent, start it in an empty folder that holds only this file, not in the repository.
2. Save the reply as `answers.md`. Do not fix anything in it.
3. Grade it. The model's code runs in our Modal sandbox (CPU only, cents), never on your computer:

```bash
python pqc/frontier/quick_test.py grade --answers answers.md --model "<model, reasoning setting>" --out results/frontier/<name>_quick.json
```

It prints the score next to our saved scores on the same 24 questions: 72.2% for our model, 15.3% for the untrained one
and 56.9% for the untrained one with the API guide (three answers per question). One question is worth about 4 points,
so a gap under about 20 points between two models means little here.

### B. Full exam

Use the model's exact OpenRouter name. Try three questions first by adding `--limit 3`: check that `unscored` is 0 and
`truncated` is 0, and read `cost_usd` (times 215 for the full run below).

```bash
# 1. Without help: what the model knows by itself
python pqc/eval/run_eval.py --model <openrouter name> --data pqc/exam.jsonl --effort medium --seeds 0 1 2 \
    --max-tokens 32000 --execute modal --out results/frontier/<name>_plain_first.json

# 2. With our API guide and rules in the prompt: the model at its best
python pqc/eval/run_eval.py --model <openrouter name> --data pqc/exam.jsonl --effort medium --seeds 0 1 2 \
    --max-tokens 32000 --context pqc/datagen/prompts/reference_card.txt pqc/datagen/prompts/rules.txt \
    --execute modal --out results/frontier/<name>_guide_first.json

# 3. The same retry our model gets, for each of the two files
python pqc/retry_slips.py --results results/frontier/<name>_plain_first.json --out results/frontier/<name>_plain.json
python pqc/retry_slips.py --results results/frontier/<name>_guide_first.json --out results/frontier/<name>_guide.json
```

- **Always run both 1 and 2.** The new functions are recent, so a model may fail 1 only because it has not seen them.
  Showing 1 alone would flatter us.
- **Cost.** One setting is 645 answers: about 0.7 million input tokens (1.2 million with the guide), and about 1 to 4
  million output tokens depending on how long the model reasons. These are estimates; the three-question try is the real
  price check. The retry adds little. Note down `cost_usd` from step 1 and 2: passes per dollar is a useful second chart.
- **Keys.** It needs `OPENROUTER_API_KEY` in `.env` and a Modal login. The person types keys, never an agent.
- **Privacy.** Choose providers that do not train on inputs in your OpenRouter settings. The exam must stay out of
  training data.
- **Never** change the exam, the tests or the prompt for one model, and never drop a bad run. If a run breaks, report it.

The page builder adds every complete `results/frontier/*_plain.json` and `*_guide.json` to the leaderboard.

| Scores to compare with, full exam | Whole exam | Modules that need migrating | Safe modules left alone |
|---|---|---|---|
| gpt-oss-20b, trained with Halo | 73.0% | 65.3% | 100% |
| gpt-oss-20b, untrained, with the guide (medium) | 56.3% | 44.1% | 98.6% |
| gpt-oss-20b, untrained, no guide (low) | 12.7% | 0% | 56.9% |

### C. Public tests

Our exam is our own work, so public tests answer two questions it cannot. **None of these has been run yet.**

**Did training damage the model's general ability?** Score the untrained and the trained model the same way; what counts
is the difference. The competition's judges also run a general check for regressions. Other models are not needed here.

| Test | Size | What it shows | How |
|---|---|---|---|
| [HumanEval+](https://github.com/evalplus/evalplus) | 164 Python tasks | Ordinary coding still works | `evalplus.evaluate --model <name> --dataset humaneval --backend openai --base-url <server>/v1 --greedy` |
| [IFEval](https://huggingface.co/datasets/google/IFEval) | 541 prompts | It still follows instructions | `lm_eval`, task `ifeval` |
| [GSM8K](https://huggingface.co/datasets/openai/gsm8k) | 1,319 test questions | Basic reasoning | `lm_eval`, task `gsm8k` |
| [MMLU, computer security](https://huggingface.co/datasets/cais/mmlu) | 100 test questions | Security knowledge | `lm_eval`, task `mmlu_computer_security` |

Start with HumanEval+ and IFEval. Both models must be served the same way first, which we have not tried: the trained
model needs its own chat template (`pqc/eval/generate.py` shows how we load it).

**Does the skill hold on code we did not write?**

| Test | Size | Fit |
|---|---|---|
| [Paired Pre-Quantum and Post-Quantum Code Snippets](https://doi.org/10.21950/7GK4MJ) (CC BY 4.0) | 800 Python pairs in 7 groups | **Closest to our task, but needs adapting.** Use only the signature and key-exchange groups. Its answers use another library (`liboqs-python`), and for ciphers, hashes and MACs it asks for changes our task calls unnecessary. So give a model its old code and check that the result works and uses ML-KEM or ML-DSA; do not compare with its answers. Published on its 80 validation pairs: GPT-4.1 without training 15.0%, GPT-4.1-mini after fine-tuning 92.5% ([paper](https://arxiv.org/abs/2606.07341)). Those numbers cannot be placed beside ours. |
| [CWEval](https://github.com/Co1lin/CWEval) | 25 Python tasks, 8 on cryptography | Is ordinary security code both working and safe? Too small for a headline. |
| [PQCMigrate-Bench](https://arxiv.org/abs/2612.06106) | 22 tasks in whole repositories, nine languages | The same goal for coding agents. Our model rewrites one file, so it cannot take this test. Best published: GPT-6.2 Sol, 12 of 22. Good evidence that the problem is hard and current. |
| [PQCImplement-Bench](https://arxiv.org/abs/2612.03088) | 15 tasks, no Python | Writing the algorithms themselves, a different job. Cite only. |

Before using a public dataset as a test, check that none of it is in our training data, and write the result down.

### What to report

Model name and version, reasoning setting, date, guide or no guide, passes out of 645, the cost, and anything that went
wrong. Say "not run" where a test was not run.

## Part 3. The questions
