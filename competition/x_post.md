# X post (draft): gpt-oss-20b, track ft-gpt-oss

Goes in `finetune.post` of `submission.yaml` once it is up, so send the post's address to the team lead. The
writeup, model and data are public. Post before Dec 14, 1:29 PM IST (Dec 13, 11:59 PM PT).

## Main post

We post-trained gpt-oss-20b with Halo to move Python crypto code to post-quantum algorithms (ML-KEM, ML-DSA, hybrid HPKE) and leave safe code alone.

On 215 unseen modules: 12.7% passed before training, 73.0% after. Writeup, model, data: https://huggingface.co/spaces/pqc-migration-model/pqc-gptoss-writeup

## Reply 1

How it works: scenarios with hidden behaviour tests, data written by gpt-oss-120b and kept only when the migrated code passes those tests in a sandbox, then LoRA SFT with Halo on 8 H100s. Answers that log private keys or use a fixed nonce are dropped even when the tests pass.

## Reply 2

Still weak: key transport, where a hybrid key must stay a pair (41%). General ability fell: IFEval 74.3 to 40.9. The untrained model with the API docs in its prompt reaches 56% on the whole exam. 215 modules from 18 scenarios are not 215 independent tests.

## Reply 3

Built for the White Circle Halo Competition (track ft-gpt-oss). Trained with Halo on Modal, data from Nebius Token Factory, baselines on OpenRouter, everything hosted on Hugging Face.

---

## Background for writing the post

**In one sentence:** we fine-tuned gpt-oss-20b so that it moves Python cryptography code to post-quantum
algorithms, and it went from passing 12.7% of our exam to 73.0%.

### The problem, in plain words

Much of today's software protects data with RSA, elliptic-curve signatures and Diffie-Hellman key exchange. A large
enough quantum computer would break all three. No such computer exists today, but data recorded now could be read later,
and code takes years to change. NIST has published replacements: ML-KEM (FIPS 203) for agreeing on keys and ML-DSA
(FIPS 204) for signatures. Someone still has to move the existing code over, module by module.

### What the model does

You give it a Python module that uses the `cryptography` library. It:

1. reports which lines use public-key cryptography that a quantum computer would break;
2. rewrites the module with ML-KEM, ML-DSA or hybrid HPKE ("hybrid" keeps a classic algorithm and adds a post-quantum
   one, so both have to be broken);
3. leaves the module alone if it is already safe.

Example: a module agrees on a key with X25519. The model reports those lines and replaces them with X25519 plus
ML-KEM-768, combining the two secrets with HKDF.

### Why this is harder than find-and-replace

The new code has to run. The key sizes, the calls and the data formats all differ, the libraries are new enough that the
untrained model barely uses them, and some modules must keep reading data written the old way. A module that needs no
change must be left untouched.

### How we built it

1. **Scenarios.** Small realistic jobs, each with old code, a correct new version and behaviour tests. The tests are
   checked against deliberately broken solutions, which they must reject.
2. **Data.** `gpt-oss-120b` (on Nebius Token Factory) wrote variations and migrated them. An example was kept only if
   its format was right, a static check passed and the tests passed in a sandbox. Answers that logged a private key,
   reused a nonce or checked with `assert` were dropped even when the tests passed: in our pilot, several answers that
   passed every test printed private keys to debug logs.
3. **Training.** LoRA (rank 64) supervised fine-tuning with Halo on 8x H100, 3 epochs, on 2,201 examples (1,871
   migrations and 330 general chat rows).
4. **Exam.** 215 modules from 18 scenarios never used for training, each with hidden tests that run the code. Every
   model answers each module three times.

### Results

| On the 215-module exam | Untrained | Trained |
|---|---|---|
| Whole exam | 12.7% (82 of 645) | **73.0% (471 of 645)** |
| Modules that need migrating | 0% | 65.3% |
| Safe modules left alone | 56.9% | 100% |
| Untrained with the API docs in its prompt | 56.3% at best | |
| Instruction following (IFEval) | 74.3 | 40.9 |
| Coding (HumanEval+) | 84.8 | 75.0 |

- The untrained model completed **no migration**.
- The fair comparison is with the untrained model given the API reference and our rules: 56.3%. The trained model is 16.7
  points above that, without needing them.
- 73.0% includes a "slip check": an answer that does not parse or uses an undefined name is asked again, up to twice.
  Without it the score is 70.2%. The untrained model got the same retries.
- On 20 real project files that use public-key cryptography, it produced post-quantum code for 17; reading them, we
  judged about 9 or 10 sensible. That is a case study, not a pass rate.

### Where it is weak

- Sending a secret key to someone (key transport): 41.0%.
- Training narrowed the model: IFEval fell from 74.3 to 40.9 and HumanEval+ from 84.8 to 75.0. It is a specialist, not a
  general assistant.
- A fault in some of our tests lets an answer drop reading of current data and still pass (11 of 215 exam modules;
  73.2% without them).
- Passing tests does not prove a design is secure. No cryptography expert has reviewed the reference solutions.
- We wrote the exam ourselves; 215 modules from 18 scenarios are not 215 independent tests.
- Python and the `cryptography` library only.

### Cost and platforms

About $58 on Modal for training and scoring (billing summary, covered by credits), about $13 for the training data
(estimated, Nebius Token Factory) and about $3 on OpenRouter for the untrained scores. Hugging Face hosts the model, data,
logs and writeup.

### Team

Ratul Shashank (lead: pipeline, training, scoring), Sachin Pandey (exam scenarios, the Ministral
training run), Raveesh Kumar and Sarthak Jain (training scenarios and data generation). Built for the White
Circle Halo Competition. Our main entry trains Ministral 3 14B on the same data (3.3% to 78.6%), with its own post and writeup.

### Links

- Writeup: https://huggingface.co/spaces/pqc-migration-model/pqc-gptoss-writeup
- Model: https://huggingface.co/pqc-migration-model/gptoss-20b-pqc-run3-3ep
- Training and exam data: https://huggingface.co/datasets/pqc-migration-model/pqc-migration-data
- Code: https://github.com/RatulShashank/halo/tree/gpt-oss
- Coding-agent logs: https://huggingface.co/datasets/pqc-migration-model/pqc-agent-logs
- Halo: https://github.com/whitecircle/halo

### Keep the post accurate

- Say "passes our tests", not "secure" or "production ready". A person still has to review a migration.
- Do not say first or only: others have fine-tuned models for this, for example arXiv 2606.07341.
- Say "on our 215-module exam" with any score, so it is clear we wrote the test.
- Quote the before and after figures together, and use the numbers above without rounding up.
