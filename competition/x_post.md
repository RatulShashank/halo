# X post (draft): both entries, Ministral first

One thread. After posting, send the team lead two addresses: the **main post** (for the Ministral entry) and
**Reply 3** (for the gpt-oss entry, since it links the gpt-oss writeup). The writeups, models and data are public.
Post before Dec 14, 1:29 PM IST (Dec 13, 11:59 PM PT).

## Main post (Ministral)

We post-trained Ministral 3 14B with Halo to move Python crypto code to post-quantum algorithms (ML-KEM, ML-DSA, hybrid HPKE) and leave safe code alone.

On 215 unseen modules: 3.3% passed before training, 78.6% after. Writeup, model, data: https://huggingface.co/spaces/pqc-migration-model/pqc-migration-writeup

## Reply 1

How it works: scenarios with hidden behaviour tests, data written by gpt-oss-120b and kept only when the migrated code passes those tests in a sandbox, then LoRA SFT with Halo on 8 H100s.

## Reply 2

It keeps its instruction following (IFEval 66.2 to 66.9). Still weak: key transport (59%) and keeping old data readable. Coding on HumanEval+ fell from 84.8 to 76.2. A person still has to review each migration.

## Reply 3 (gpt-oss)

Second model, same data: gpt-oss-20b went from 12.7% to 73.0% on the same exam, but its IFEval fell from 74.3 to 40.9, so Ministral is our lead. gpt-oss writeup: https://huggingface.co/spaces/pqc-migration-model/pqc-gptoss-writeup

## Reply 4

Built for the White Circle Halo Competition (tracks ft-mistral and ft-gpt-oss). Trained with Halo on Modal, data from Nebius Token Factory, baselines on OpenRouter, hosted on Hugging Face.

---

## Background for writing the posts

**In one sentence:** we fine-tuned Ministral 3 14B so that it moves Python cryptography code to post-quantum
algorithms, and it went from passing 3.3% of our exam to 78.6%. A second model, gpt-oss-20b, went from 12.7% to
73.0% on the same data.

Keep Ministral at the centre; bring up gpt-oss only as the second result.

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

### Ministral results (the headline)

| On the 215-module exam | Untrained | Trained |
|---|---|---|
| Whole exam | 3.3% (21 of 645) | **78.6% (507 of 645)** |
| Modules that need migrating | 0% | 72.5% |
| Safe modules left alone | 14.6% | 100% |
| Instruction following (IFEval) | 66.2 | 66.9 |
| Coding (HumanEval+) | 84.8 | 76.2 |

- The untrained model completed **no migration**. Many of its answers miss the asked format; judged on code alone it
  reaches 12.2%, all of it safe modules.
- By kind, trained: key agreement 85.9%, mixed 80.6%, signatures 77.4%, key transport 59.0%.
- Instruction following held; coding fell by 8.6 points.
- Why this is our main entry: the same data on gpt-oss-20b gave 73.0% but lost much of its instruction following
  (IFEval 74.3 to 40.9). We chose Ministral after looking at exam results.

### Where Ministral is weak

- Sending a secret key to someone (key transport): 59.0%.
- Modules that must keep reading old data pass 46 of 96.
- A fault in some of our tests lets an answer drop reading of current data and still pass. It affects 11 of the 215 exam
  modules (78.9% without them) and some training rows.
- We wrote the exam ourselves; 215 modules from 18 scenarios are not 215 independent tests.
- No cryptography expert has reviewed the reference solutions.
- Python and the `cryptography` library only. We did not measure general knowledge, math or tool use.

### Cost and platforms

Training cost about $11 (about 20 minutes on 8x H100, estimated); the two exam scorings $10 (billed, Modal). The training
data cost about $13 (estimated, Nebius Token Factory). Modal billed $147 for the whole project, both entries and every
experiment. OpenRouter for early untrained comparisons, Hugging Face for the model, data and writeup.

### Second model: gpt-oss-20b

| On the same 215-module exam | Untrained | Trained |
|---|---|---|
| Whole exam | 12.7% | 73.0% |
| Instruction following (IFEval) | 74.3 | 40.9 |
| Coding (HumanEval+) | 84.8 | 75.0 |

- Untrained, but given the API reference and our rules in the prompt, it reaches 56.3% at best.
- 73.0% includes a "slip check" (an answer that does not parse or uses an undefined name is asked again, up to twice);
  without it the score is 70.2%.
- Key transport: 41.0%. It is the weaker entry, and it lost much of its general ability, which is why Ministral leads.

### Team

Ratul Shashank (lead: pipeline, training, scoring), Sachin Pandey (exam scenarios, the Ministral
training run), Raveesh Kumar and Sarthak Jain (training scenarios and data generation). Built for the White
Circle Halo Competition.

### Links

**Ministral (main)**

- Writeup: https://huggingface.co/spaces/pqc-migration-model/pqc-migration-writeup
- Model: https://huggingface.co/pqc-migration-model/ministral3-pqc-1
- Code: https://github.com/RatulShashank/halo/tree/mistral

**gpt-oss**

- Writeup: https://huggingface.co/spaces/pqc-migration-model/pqc-gptoss-writeup
- Model: https://huggingface.co/pqc-migration-model/gptoss-20b-pqc-run3-3ep
- Code: https://github.com/RatulShashank/halo/tree/gpt-oss

**Shared**

- Training and exam data: https://huggingface.co/datasets/pqc-migration-model/pqc-migration-data
- Coding-agent logs: https://huggingface.co/datasets/pqc-migration-model/pqc-agent-logs
- Organisation: https://huggingface.co/pqc-migration-model
- Halo: https://github.com/whitecircle/halo

### Keep the posts accurate

- Say "passes our tests", not "secure" or "production ready". A person still has to review a migration.
- Do not say first or only: others have fine-tuned models for this, for example arXiv 2606.07341.
- Say "on our 215-module exam" with any score, so it is clear we wrote the test.
- Quote the before and after figures together, and use the numbers above without rounding up.
