# Migrating Python code to post-quantum cryptography with gpt-oss-20b

Draft. Text in [brackets] waits for a real run.

## What and why

Large quantum computers would break RSA, elliptic-curve signatures and key exchange. NIST has published replacements
(ML-KEM, FIPS 203; ML-DSA, FIPS 204), and existing code has to be moved to them. We post-train `openai/gpt-oss-20b` to
do that for Python modules that use `cryptography`: report what is vulnerable, rewrite it, and leave safe code alone.

The untrained model barely uses the new APIs: on our 215-module exam it passes 12.7%
(10.1% when it reasons longer), never by completing a migration, and it rewrites code that needed no change about half the
time. After training with Halo it passes 73.0% (70.2% without the slip check described below).

## Method

- **Scenarios.** Each is a job, an old module, a correct new module and behaviour tests. Tests are checked against
  deliberately broken solutions, which they must reject. Exam scenarios are never used for training.
- **Data.** gpt-oss-120b writes new old-style modules per scenario and migrates them. An example is kept only if its
  format and labels are right, a static check passes and the behaviour tests pass in a sandbox. While writing training
  answers the teacher is told which role the cryptography plays; the trained model is not.
- **Safety filters.** Passing tests is not enough. An answer is dropped if its code logs a private key, seed or shared
  secret, encrypts with a fixed nonce, or makes a check with `assert`. In our pilot, several answers that passed every
  test printed private keys to debug logs.
- **Classic Diffie-Hellman.** The generator writes a placeholder for the prime and the pipeline fills in RFC 3526
  group 14, computed from its formula: every prime the model typed itself was wrong, and the tests still passed.
- **Exam.** 215 modules from 18 scenarios never trained on: 38 written by hand and at most 10 generated per scenario,
  each passing its own behaviour tests (`pqc/exam.jsonl`). Ten scenarios were written by Ratul Shashank's agent before
  training; eight were written later by Sachin Pandey, whose agent could see part of our training pipeline, so they are not
  fully independent (see Limits). An answer that migrates correctly but runs over three times the old module's length
  plus 30 lines counts as a failure.
- **Exam change.** The first version had 222 modules from 19 scenarios. After four models had been scored we found that
  one of Sachin Pandey's scenarios (7 modules) could not be passed: its test hands the new public key over under a dictionary name
  that neither the contract nor the old code mentions. We dropped it and regraded every saved result from its stored
  verdicts, with no model rerun (`pqc/regrade.py`). Every number below is on the 215 modules. Dropping the scenario
  raised our models by about two points and the untrained model by 0.3 to 1.7, so it widened our lead slightly. No model
  had passed any of the 7, and no ranking changed. On the original 222, our three scorings are 68.9%, 66.2% and 68.9%.
- **Training.** Halo SFT, LoRA (rank 64) on attention and experts, 8-way expert parallelism on 8x H100.
  Config: `competition/pqc-sft.yaml`.

## Results

### Before and after training

Same 215 modules, same hidden tests, three answers per module on each side:

| Pass rate | Before training | After training | Change |
|---|---|---|---|
| **Whole exam** | 12.7% (82 of 645) | **73.0% (471 of 645)** | **+60.3 points, 5.7 times as many passes** |
| Modules that need migrating | 0% (0 of 501) | 65.3% (327 of 501) | +65.3 points |
| Safe modules, correctly left alone | 56.9% (82 of 144) | 100% (144 of 144) | +43.1 points |

[[BEFORE_AFTER]]

"Before" is `openai/gpt-oss-20b` with the same task prompt and low reasoning effort, its better setting without help (at
medium effort it passes 10.1%). Its three scorings gave 14.4%, 13.0% and 10.7%; ours gave 74.4%, 71.6% and 73.0%. The slip check is part of the system, not of the model: when an answer uses a name nothing defines or does not parse, the model is asked again, up to twice. Without it the same answers score 70.2% (453 of 645). The untrained model got the same retries, and its no-help score did not change. Every pass
before training was safe code left alone. The untrained model ran through OpenRouter and ours on one H100.

**The harder comparison.** Given the API reference and our rules in the prompt, the untrained model reaches 56.3% at best (with the same retries).
Our model, without them, is 16.7 points above that.

### Every setting we scored, before the slip check

| Model | Pass rate on 215 items | Key transport | Key agreement | Mixed | Signature | No change |
|---|---|---|---|---|---|---|
| gpt-oss-20b, reasoning low / medium | 12.7% / 10.1% | 0% / 0% | 0% / 0% | 0% / 0% | 0% / 0% | 57% / 45% |
| gpt-oss-20b with the API reference and rules in the prompt, low / medium | 37.8% / 54.9% | 3% / 29% | 4% / 35% | 7% / 31% | 63% / 66% | 86% / 98% |
| Ours (3 epochs), seed 0 | 71.2% (153) | 39.3% | 88.5% | 62.5% | 76.8% | 100% |
| Ours (3 epochs), seed 1 | 68.4% (147) | 32.8% | 73.1% | 62.5% | 80.4% | 100% |
| Ours (3 epochs), seed 2 | 71.2% (153) | 36.1% | 76.9% | 70.8% | 82.1% | 100% |

The untrained rows average three seeds per item (1,332 answers each, OpenRouter, $0.98 in all); ours are one seed per
scoring; the three scorings average 70.2%. Our scenarios: 72.3%, 71.5% and 75.4%; Sachin Pandey's eight scenarios: 69.4%,
63.5% and 64.7%. For the untrained model with the reference, our scenarios score 36.4% / 55.9% and Sachin Pandey's
40.0% / 53.3%. Our model beats the best untrained setting by 13 to 16 points overall, and the untrained model with no
help by about 58. The same model, scored with different sampling seeds, differed on 38 to 46 of the 215 items between
any two scorings, so differences of 2 to 3 points between our runs are not meaningful. Two other trainings, scored once
each on the same exam, gave 69.3% (2 epochs, same data) and 66.5% (2 epochs, more key-transport data). Key transport,
where the model must keep the hybrid key as a pair, is the weakest kind.

### Every setting we scored, with the slip check on (the reported result)

| Model | Pass rate on 215 items | Key transport | Key agreement | Mixed | Signature | No change |
|---|---|---|---|---|---|---|
| gpt-oss-20b, reasoning low / medium | 12.7% / 10.1% | 0% / 0% | 0% / 0% | 0% / 0% | 0% / 0% | 57% / 45% |
| gpt-oss-20b with the API reference and rules in the prompt, low / medium | 39.4% / 56.3% | 5% / 31% | 5% / 36% | 14% / 35% | 64% / 67% | 86% / 99% |
| Ours (3 epochs), seed 0 | 74.4% (160) | 42.6% | 88.5% | 79.2% | 78.6% | 100% |
| Ours (3 epochs), seed 1 | 71.6% (154) | 41.0% | 76.9% | 66.7% | 80.4% | 100% |
| Ours (3 epochs), seed 2 | 73.0% (157) | 39.3% | 76.9% | 79.2% | 82.1% | 100% |

Averaged: 73.0% (471 of 645), 16.7 points above the best untrained setting and 60.3 above the untrained model with no help.
The retry added 2.8 points to our model and 1.4 to the best untrained setting.

**A second stage that did not help.** We also ran DPO (LoRA on attention and experts, 44 steps, about 3 minutes on 8x
H100) on top of the 3-epoch model, using 371 pairs: the teacher's verified answer against a rejected one for the same
module. It scored 72.1% (155 of 215) in one scoring, inside the spread of the 3-epoch model alone (68.4% to 71.2%), and
we did not use it. The mixed kind moved the most between runs: 24 modules from two scenarios, 62.5% to 70.8% for the
3-epoch model and 87.5% for the 2-epoch one, which is a few modules.

**Same 30 items, before and after.** The 30 hand-written modules of our ten exam scenarios are part of the 215. The
untrained model was scored on them with three seeds at two reasoning settings; our models once or twice, one seed each.

| Model | Pass rate on the 30 |
|---|---|
| gpt-oss-20b, no help, reasoning low / medium | 14.4% / 5.6% |
| gpt-oss-20b with the API reference and rules in the prompt, low / medium | 33.3% / 56.7% |
| Ours, 2 epochs | 80.0% (24 of 30) |
| Ours, 3 epochs, seed 0 / seed 1 | 76.7% / 70.0% |
| Ours, 2 epochs with more key-transport data | 70.0% |

On these 30 items the trained model is well above the untrained model with no help, and 14 to 24 points above it with
the reference in the prompt (best untrained setting, 56.7%). Thirty items from one attempt is a rough guide: the 2-epoch
model scored 60% on the same 30 in an earlier scoring and 80% in this one, so the spread is about 10 points.

The reference-in-the-prompt row matters. In an early test on easier, hand-written modules it lifted the untrained
model from 16.7% to 80%; on harder ones to 44.4% at most. A fine-tune has to be judged against that, not only against
the bare model.

## Reading the scores

Our model does two things with each module: it **decides** whether the module needs migrating, and then it **writes the
new code**. Precision, recall and F1 only describe the decision. Calling "needs migrating" the positive class:

- **Recall:** of the modules that needed migrating, the share the model flagged.
- **Precision:** of the modules the model flagged, the share that really needed it.
- **F1:** precision and recall combined in one number. 1.00 is perfect.

The right answer for the decision is a label written with each scenario. For the code it is the hidden tests.

[[MATRICES]]

| Model, three scorings (645 answers) | Precision | Recall | F1 | New code works (of modules that need migrating) |
|---|---|---|---|---|
| gpt-oss-20b, reasoning low | 0.89 | 0.80 | 0.84 | 0% |
| gpt-oss-20b, reasoning medium | 0.87 | 0.97 | 0.92 | 0% |
| gpt-oss-20b with the API reference and rules, low | 0.98 | 0.94 | 0.96 | 24.0% |
| gpt-oss-20b with the API reference and rules, medium | 1.00 | 0.96 | 0.98 | 42.5% |
| **Ours (3 epochs)** | **1.00** | **1.00** | **1.00** | **61.7%** |

An answer we could not read counts as a miss.

**The F1 of 1.00 is not our result.** The decision is easy on this exam: a one-line rule, "does the module import a
public-key algorithm?", also gets all 215 right. What training adds is code that works, 61.7% against 42.5% for the best
untrained setting (without the slip check; 65.3% with it). The average is higher than that because it includes the 48 modules that need no change, and our
model passes all of them.

## Real files

The exam uses code written for this project, so we also ran the model on files from real projects: 20 that use
public-key cryptography and 6 that use only safe cryptography, from a public dataset (figshare 24805440). They were picked
by a hash of their text, before any model saw them. They have no hidden tests, so this is a case study, not a pass rate.

| | Ours (3 epochs) | gpt-oss-20b, reasoning low |
|---|---|---|
| Needed migrating, and the answer uses post-quantum algorithms | 17 of 20 | 0 of 20 |
| Of those, no undefined or invented name | 14 of 17 | none |
| Safe files left alone | 5 of 6 | 2 of 6 |
| Decision: precision / recall / F1 | 0.94 / 0.85 / 0.89 | 0.80 / 0.60 / 0.69 |

The labels here come from the import rule above, not from a person. Both models were asked again, at most twice, when an
answer did not parse or used an undefined name. Reading the model's stated findings, we judged about 9 or 10 of the 17
migrations sensible. About 5 were not: they treat certificate, TLS or key-generation code as if it encrypted or signed
data. One turned a certificate-request tool into key encryption. Code like that is outside what we trained on.

Three of the 26 files had also served as idea sources (names only) for our scenarios: two exam scenarios, and one training
scenario that gave no training rows. No code from any of the 26 was in the training data.

## Other base models, untrained

Before choosing gpt-oss-20b we scored four other partner-track models untrained, through OpenRouter at medium reasoning,
on an earlier, smaller version of the exam: 30 easy items and 33 hard ones (three attempts each; Muse Spark Open one),
with and without the API reference and rules in the prompt. None was trained, since that would change the track.
This is an early comparison, not the 215-module exam, and the gpt-oss-20b row comes from earlier runs.

| Model | Easy, no docs | Easy, docs | Hard, no docs | Hard, docs |
|---|---|---|---|---|
| Muse Spark Open (816B) | not run | 80.0% | not run | 69.7% |
| Ministral 14B | 3.3% | 43.3% | 0.0% | 46.5% |
| gpt-oss-20b | 5.6% | 56.7% | 0.0% | 42.2% |
| Inkling-2-Mini | 3.3% | 13.3% | 2.0% | 25.3% |
| Nemotron 3.5 Lightning | 0.0% | 0.0% | 0.0% | 0.0% |
| **gpt-oss-20b, trained, 2 epochs (ours)** | **80.0%** | not applicable | **44.4%** (9 items) | not applicable |
| **gpt-oss-20b, trained, 3 epochs (ours)** | **76.7% / 70.0%** | not applicable | **44.4% / 55.6%** (9 items) | not applicable |

Our trained models are used without documentation, so they are compared with the no-docs columns. On the easy items the
2-epoch model passes 80% and the 3-epoch model 77% and 70% (two scorings, one seed each; on 30 items a single scoring
can move by about 10 points). Every untrained model in this table scores 6% or less there without documentation. Given the
documentation, untrained gpt-oss-20b reaches 56.7% and Ministral 14B 43.3%, so training adds 13 to 23 points over the
base model's best case. Muse Spark Open with the documentation (80%), a model about 40 times larger, is level with our
2-epoch model and a few points ahead of the 3-epoch one: **we do not claim to beat it**. This table is a small, early
comparison. We did not rerun these models on the 215-module exam.

The hard column cannot be compared the same way: 24 of the 33 hard items come from scenarios we trained on, so the
trained models were scored only on the 9 hard items from our three unseen scenarios (44% to 56%). Untrained gpt-oss-20b
scores 0% on those 9 without documentation and 33% with it (re-scored on the 215-module exam).

None of the four models in this table does the task without documentation. With documentation gpt-oss-20b is ahead of Ministral 14B on the easy items (56.7% against 43.3%) and behind it on the hard ones (42.2% against 46.5%); only Muse Spark Open,
about 40 times larger, is clearly ahead. Two rows undersell their model: all 30 of Nemotron's easy answers were empty
(19 hit the 8,192-token limit, so it seems to spend its whole allowance thinking), and 24 of 30 Inkling-2-Mini answers did
not parse as our JSON format. Neither was rerun with a larger limit or looked into further.

## Reproduce

```bash
python pqc/eval/score.py --model pqc-migration-model/gptoss-20b-pqc-run3-3ep --seed 0 --tries 2 --disposable-container
```

Scored on one H100 with `transformers`, temperature 0.7, top-p 0.95, up to 6,144 new tokens. The submitted model was
trained for three epochs on `built2/train.jsonl` (2,201 rows) with `competition/pqc-sft.yaml`, launched through
`pqc/train_modal.py`; the file is in the dataset repository `pqc-migration-model/pqc-migration-data`. Use `--seed 0`, `1`
and `2` for the three scorings, about 40 to 50 minutes each, and `--model openai/gpt-oss-20b` for the untrained model. Adding
`--sample 12` scores a fixed 12 modules as a quick check (`run.command`, 3.6 minutes); without it, all 215 modules give the reported result (`eval_command`).

## Limits

- Our tests check that code runs and rejects tampering, not that its design is sound. Two examples from reading the
  model's answers: all 9 key-agreement answers feed HKDF without the transcript (the ephemeral public key and the
  ML-KEM ciphertext), which the rules we gave the teacher ask for but neither scenario's reference solution or tests
  do; and in the ledger scenario all 4 answers give new ML-DSA records the same `v1:` label as old ECDSA ones, so the
  old algorithm can never be switched off. Both pass or fail the tests regardless.

- Passing our tests does not show that the output works with other systems or implementations.
- No cryptography expert has reviewed the reference solutions.
- The exam uses our own scenarios, written by this team. Most exam modules were generated by the same model that
  generated the training modules. Sachin Pandey's agent, which wrote eight of the 18 scenarios, could see part of the training
  pipeline.
- The exam has 18 scenarios, so its 215 modules are not 215 independent tests; the 24 "mixed" modules come from two
  scenarios.
- Only Python and `cryptography`.
- A fault in our tests, found on Dec 12. Some generated "old" modules write one format but also read an older one, and
  their test checks only the older one. 11 of the 215 exam modules are affected; without them the score is 73.2%.
  Some training rows of the same kind teach the model to drop reading of current data and still pass. Check this on any
  module that must keep reading stored data.
- Training narrowed the model: it is a specialist, not a general assistant. On public tests it scored lower than the untrained model (HumanEval+ 84.8% to 75.0%, IFEval prompt-level strict 74.3% to 40.9%); the saved results are in results/general/.

## Related work

Others measure the same problem in different ways, so their numbers cannot be compared with ours:

- [PQCMigrate-Bench](https://arxiv.org/abs/2612.06106) asks coding agents to migrate whole projects. The best published
  result is 12 of 22 tasks (GPT-6.2 Sol).
- An [evaluation on 800 Python code pairs](https://arxiv.org/abs/2606.07341) also finds that fine-tuning matters: on 80
  held-out pairs, GPT-4.1 passed 15.0% without training and GPT-4.1-mini 92.5% after it. The
  [pairs](https://doi.org/10.21950/7GK4MJ) target another library, `liboqs-python`.
- [PQCImplement-Bench](https://arxiv.org/abs/2612.03088) tests writing the algorithms themselves, in other languages.

## Third-party materials

openai/gpt-oss-20b and gpt-oss-120b (Apache-2.0); pyca/cryptography 50.0.1; Halo 1.3.0 (image `halo:hopper-1.3.0`); general chat rows from
HuggingFaceH4/ultrachat_200k (MIT), if used. A public code dataset (figshare 24805440) was read in a sandbox for
scenario ideas, and 26 of its files were used for the case study in "Real files". None of its code is in our training data
or our repository.

Team lead: @RatulShashank (Ratul Shashank)

## Platforms used

| Platform | What we used it for |
|---|---|
| Modal | All GPU work. Training: five launches on 8x H100 (LoRA, expert parallelism), four of them finished, 7 to 10 minutes each; one was lost at its final checkpoint save and repeated. The submitted model is the three-epoch one. Scoring: about fifteen scorings of 54 to 222 items on 1x H100, roughly 40 minutes per full exam scoring. One DPO run (a second launch after a failed first one) on 8x H100. Sandbox: every model-written module, answer and test ran in Modal CPU sandboxes, never on a laptop. About $58 in total (Modal's billing summary, covered by credits), counting runs that were lost to a dropped connection or a failed checkpoint save. |
| Token Factory by Nebius | Generated the training data with `openai/gpt-oss-120b`: new old-style modules, and migrated answers from a teacher that was told which role the cryptography plays. About 15 million tokens in Ratul Shashank's runs (pilot, targeted key-transport rounds, exam modules, prompt tests), plus Raveesh Kumar's and Sarthak Jain's generation shares. About $13 in total (our estimate from the token counts: Nebius reports tokens, not dollars). |
| OpenRouter | Scored the untrained model: 2,664 answers on the 222-module first version of the exam (with and without the API reference in the prompt, reasoning low and medium, three seeds) for $0.98, earlier probes of the task difficulty, and early untrained runs of four other partner models ($1.57, plus $0.23 for a fifth that was stopped). About $3 of a $15 limit. |
| Hugging Face | Hosted the trained model, the training data, the coding-agent session logs and this page. |
| Halo | The training itself: `scripts/training/sft.py` with `competition/pqc-sft.yaml`. |
