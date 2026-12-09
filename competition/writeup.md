# Migrating Python code to post-quantum cryptography with gpt-oss-20b

Draft. Text in [brackets] waits for a real run.

## What and why

Large quantum computers would break RSA, elliptic-curve signatures and key exchange. NIST has published replacements
(ML-KEM, FIPS 203; ML-DSA, FIPS 204), and existing code has to be moved to them. We post-train `openai/gpt-oss-20b` to
do that for Python modules that use `cryptography`: report what is vulnerable, rewrite it, and leave safe code alone.

The untrained model barely uses the new APIs: on our 222-module exam it passes 9.8% to 12.3% (depending on how long it may reason), and it rewrites code that needed no change about half the time.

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
- **Exam.** 222 modules from 19 scenarios never trained on: 39 written by hand and at most 10 generated per scenario,
  each passing its own behaviour tests (`pqc/exam.jsonl`). Ten scenarios were written by the lead's agent before
  training; nine were written later by a teammate whose agent could see part of our training pipeline, so they are not
  fully independent (see Limits). An answer that migrates correctly but runs over three times the old module's length
  plus 30 lines counts as a failure.
- **Training.** Halo SFT, LoRA (rank 64) on attention and experts, 8-way expert parallelism on 8x H100.
  Config: `competition/pqc-sft.yaml`.

## Results

| Model | Pass rate on 222 items | Key transport | Key agreement | Mixed | Signature | No change |
|---|---|---|---|---|---|---|
| gpt-oss-20b, reasoning low / medium | 12.3% / 9.8% | 0% / 0% | 0% / 0% | 0% / 0% | 0% / 0% | 57% / 45% |
| gpt-oss-20b with the API reference and rules in the prompt, low / medium | 36.6% / 53.2% | 3% / 29% | 4% / 35% | 7% / 31% | 56% / 59% | 86% / 98% |
| Ours (3 epochs), seed 0 | 68.9% (153) | 39.3% | 88.5% | 62.5% | 68.3% | 100% |
| Ours (3 epochs), seed 1 | 66.2% (147) | 32.8% | 73.1% | 62.5% | 71.4% | 100% |

The untrained rows average three seeds per item (1,332 answers each, OpenRouter, $0.98 in all); ours are one seed per
scoring. Our scenarios: 72.3% and 71.5%; the nine teammate scenarios: 64.1% and 58.7%. For the untrained model with
the reference, our scenarios score 36.4% / 55.9% and the teammate's 37.0% / 49.3%. Our model beats the best untrained
setting by 13 to 16 points overall, and the untrained model with no help by about 55. The same model, scored twice with a
different sampling seed, changed on 46 of 222 items, so differences of 2 to 3 points between our runs are not
meaningful. Two other trainings, scored once each on the same exam, gave 67.1% (2 epochs, same data) and 64.4% (2 epochs, more
key-transport data). Key transport, where the model must keep the hybrid key as a pair, is the weakest kind.

**Same 30 items, before and after.** The 30 hand-written modules of our ten exam scenarios are part of the 222. The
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

## Reproduce

```bash
python pqc/eval/score.py --model [model] --seed 0 --disposable-container
```

[Training command, data address, GPU type, minutes.]

## Limits

- Passing our tests does not show that the output works with other systems or implementations.
- No cryptography expert has reviewed the reference solutions.
- The exam uses our own scenarios, written by this team. Most exam modules were generated by the same model that
  generated the training modules. A teammate's agent that wrote nine of the 19 scenarios could see part of the training
  pipeline.
- The exam has 19 scenarios, so its 222 modules are not 222 independent tests; the 24 "mixed" modules come from three
  scenarios.
- Only Python and `cryptography`.

## Third-party materials

openai/gpt-oss-20b and gpt-oss-120b (Apache-2.0); pyca/cryptography 50.0.1; Halo 1.3.0 (image `halo:hopper-1.3.0`); general chat rows from
HuggingFaceH4/ultrachat_200k (MIT), if used. A public code dataset (figshare 24805440) was read in a sandbox for
scenario ideas only; none of its code is used.

Team lead: @RatulShashank

## Platforms used

| Platform | What we used it for |
|---|---|
| Modal | [Training on 8x H100, scoring on 1x H100, sandbox for model-written code: hours] |
| Nebius Token Factory | [Number of modules and answers generated with gpt-oss-120b] |
| OpenRouter | Early scores of the untrained model |
| Hugging Face | Model, data, agent logs, this page |
