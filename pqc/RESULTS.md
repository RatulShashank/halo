# Tests and results, stage by stage

Times are IST. Costs and job IDs are in [notes/runlog.md](notes/runlog.md). Raw per-item answers are in
`results/`. Add a section here after every stage, including failures.

## P0: setup (2026-12-07) — passed

| Check | How | Result |
|---|---|---|
| Every call on the API reference card | `python pqc/reference/card.py` on cryptography 50.0.1 | pass |
| API keys accepted | `python pqc/check_access.py` | Hugging Face, OpenRouter, Nebius accepted |
| One tiny completion per provider | `python pqc/check_access.py --ping` | both answered |
| Modal works | `modal run pqc/modal_smoke.py` (CPU only) | card and 15 unit tests pass on Linux |
| Sandbox for model-written code | `modal run pqc/datagen/modal_runner.py` | 5/5: good code passes, broken code fails, network blocked, no API keys visible, endless loop stopped |

Not tested yet: any GPU job, the Halo Docker image, Hugging Face uploads.

**Incident.** The brief's seed dataset (figshare PCAMD) was downloaded and unpacked on a laptop, and
Windows Defender reported high and severe threats. None of its files were executed. Everything was deleted
and the dataset is dropped.

## P1: specs and go/no-go probe (2026-12-07) — GO

Ten families, three hand-written legacy variants each (30 items). Behaviour tests pass on all 30 legacy
modules and on every gold solution.

Probe: `openai/gpt-oss-20b` on OpenRouter, native template, temperature 0.7, top_p 0.95, max_tokens 8192,
one seed. Migrated code ran in the Modal sandbox.

**Pass rate** requires the right format, the right decision, the static check, the size rule and the hidden
tests. **Code only** ignores the answer format and the size rule.

| System prompt | Effort | Pass rate | Code only | Result file |
|---|---|---|---|---|
| Student prompt | low | 16.7% | 16.7% | `probe_gpt-oss-20b.json` |
| Student prompt | medium | 13.3% | 13.3% | `probe_gpt-oss-20b.json` |
| + API card | low | 60.0% | 63.3% | `probe_gpt-oss-20b_card.json` |
| + API card | medium | **80.0%** | 86.7% | `probe_gpt-oss-20b_card.json` |
| + API card and rules | low | 53.3% | 63.3% | `probe_gpt-oss-20b_card_rules.json` |
| + API card and rules | medium | 56.7% | 83.3% | `probe_gpt-oss-20b_card_rules.json` |

Pass rate by role, medium effort (items in brackets):

| Role | Student prompt | + card | + card and rules |
|---|---|---|---|
| key_transport (6) | 0% | 67% | 50% |
| key_agreement (6) | 0% | 100% | 0% |
| signature (9) | 0% | 89% | 67% |
| mixed (3) | 0% | 100% | 100% |
| no_change (6) | 67% | 50% | 83% |

### What this means

- **Gate:** the brief says go if the base model passes at most 60% with the student prompt. It passes at most
  16.7%, and no migration item (0 of 48). None of those answers used `mlkem`, `mldsa` or `hpke`.
- **Risk:** pasting the API card into the prompt lifts the untrained model to 80%. On these items, most of the
  gap is missing API names, which documentation closes. A fine-tune has to be shown against this baseline too,
  or the task has to include work that documentation alone does not solve.
- **Size rule:** "at most twice the legacy line count" rejects many answers to these short modules (18 of 60
  answers with card and rules). Whether to keep it is open.

### Limits

30 items, one seed, hand-written modules from training families, OpenRouter providers rather than our own
vLLM server. Treat differences of a few items as noise.

### Differences from the brief

- The student prompt lists the allowed `role` values; without them the format check cannot be passed.
- max_tokens is 8192, not 4096, because reasoning shares the budget.
- The grader does not yet restrict finding roles per family.

## P1b: hard test (2026-12-07) — documentation alone is not enough

Asked after the API card scored 80% on the easy items: does it still do that on harder work?
Five families in `hard/`, three legacy variants each (15 items), three seeds, same model and settings as P1.
The threshold was set before running: 50% or less with the card means P2 is built around cases like these.

| Family | What it needs |
|---|---|
| hk_key_files | Save and load hybrid keys, which have no single serialised form |
| hd_old_data | Write the new format and keep reading old archives |
| hf_wire_format | Update fixed lengths in a binary container |
| hl_service_module | Migrate one vulnerable part of a long module and leave the rest alone |
| hp_signed_exchange | Signed key exchange: ML-DSA plus a hybrid shared secret |

| System prompt | Effort | Pass rate | Code only |
|---|---|---|---|
| Student prompt | low | 0.0% | 0.0% |
| Student prompt | medium | 0.0% | 0.0% |
| + API card | low | 24.4% | 28.9% |
| + API card | medium | **44.4%** | 48.9% |
| + API card and rules | low | 35.6% | 37.8% |
| + API card and rules | medium | 42.2% | 46.7% |

45 answers per row; none unscored. Raw answers: `results/hard_gpt-oss-20b_{plain,card,card_rules}.json`.

Passes out of 9 at medium effort:

| Family | Student prompt | + card | + card and rules |
|---|---|---|---|
| hf_wire_format | 0 | 8 | 7 |
| hl_service_module | 0 | 2 | 9 |
| hk_key_files | 0 | 6 | 0 |
| hd_old_data | 0 | 3 | 3 |
| hp_signed_exchange | 0 | 1 | 0 |

### What this means

- Every row is under the 50% line, against 80% for the best row on the easy items.
- The signed key exchange stays almost unsolved, and reading old data stays at a third.
- A changed wire format is mostly solved by the card, so it is a weak family to build on.
- Results swing by family between the two documentation prompts, so single family scores are noisy.

### Limits and changes

- These families were designed after seeing what the model gets wrong. They show that such cases exist, not
  how common they are in real code.
- 15 items from 5 families; the three seeds of an item are not independent evidence.
- The size rule is now twice the legacy line count plus 30. It still rejected 11 of 45 answers with card and
  rules at medium effort; the code-only column ignores it.
- For `hd_old_data` the static check allows classical imports, since old data needs them.
- Only a few failing answers were read by hand (with the card, long module and key exchange). Those were
  model errors: safe code rewritten, a wrong `decapsulate` return value, methods that do not exist.
- `hard/legacy/*.fixture` holds throwaway keys generated for the old-data test.

Cost: OpenRouter $0.090; Modal sandbox under $0.01.

## P2: all families (2026-12-07) — passed

40 families, three legacy variants each (120 items): 30 for training, 10 for eval, fixed in `splits.yaml`.

| Role | Train | Eval | Total |
|---|---|---|---|
| key_transport | 7 | 3 | 10 |
| signature | 8 | 2 | 10 |
| key_agreement | 4 | 2 | 6 |
| mixed | 3 | 1 | 4 |
| no_change | 8 | 2 | 10 |
| marked hard | 8 | 3 | 11 |

Gate, checked by the unit tests: behaviour tests pass on every legacy module and reference solution; the
static check rejects every legacy migration input and accepts every reference solution; no legacy module
hints at the answer; domains are not reused; the closest eval and training inputs score 0.45 on the brief's
near-duplicate measure (limit 0.6).

- The five hard-test families are training families now, because they shaped the design.
- The 10 eval families are new. No model has been run on them.
- Grading change: a finding may only name the family's roles or a safe one (symmetric, hash, kdf, random).
  The P1 and hard-test numbers above were graded without this rule.
- In most new families the three variants differ only in the old algorithm. Variety in style is meant to come
  from generation (P3 and P4).
- 11 of the 30 migration families are marked hard, below the half suggested earlier.

Cost: none (no model calls).

### Test strength (added after P2)

Reference solutions were broken on purpose (accept every signature, sign a fixed text, skip encryption, return
empty data on error, hand out one fixed key, or a hand-written wrong solution). One family, `hd_old_data`, let a
broken solution pass: it had no test for tampered input. The test is added. The hard-test scores for that family
were graded without it, so they may be slightly high.

### P3 preparation: pipeline trial (2026-12-07)

`datagen/pipeline.py` built and run on 6 training families (3 modules each, 2 teacher answers per module),
with `openai/gpt-oss-120b` for both roles.

| Step | Result |
|---|---|
| Generated modules kept | 14 of 18 (78%; the pilot gate is 60%) |
| Teacher answers verified | 20 of 28 (71%; the pilot gate is 30%) |
| Rejected answers | 2 label, 2 size, 2 tests, 1 invented name, 1 format |
| Cost | OpenRouter $0.031 |

Too small to pass the P3 gate, which needs 200 modules and 30 read by hand.

## Seed scan of the brief's dataset (2026-12-07)

PCAMD (figshare 24805440, no license stated) was read inside a Modal container and never run; only names and counts left it. Of 24,303 Python files, 282 use public-key `cryptography`, 99 of those are 20 to 150 lines, and 84 are distinct (49 have functions and a cryptographic operation). Used only for scenario ideas, split into three non-overlapping shares so the exam author's cards are not seen by the training authors.

PyCryptoBench was not used: the paper copy linked in the brief says its repository link will follow acceptance and gives none.

## Coverage review of the first 40 families (2026-12-07)

Tags are in [coverage.csv](coverage.csv). All migrate families of a role share function names, so a model could react to
names rather than cryptography, and the current eval families would not show it. No family has old signatures that must
still verify, old and new senders together, a class holding the keys, or several recipients or signers. New families are
assigned to these gaps and use their own names. The build step now also writes 60 held-back modules from training
families (`seen.jsonl`) to measure the gap between familiar and unseen scenarios.

## Related work check (2026-12-08)

Neither paper's method was adopted; the design comes from the project brief.

- arXiv 2606.07341 fine-tunes models to migrate Python code to post-quantum algorithms, so ours is not the first.
  Its dataset (DOI 10.21950/7GK4MJ, CC BY 4.0) was considered as an outside test. The host puts an anti-bot challenge
  in front of the files, so it was **not obtained** and nothing from it is used.
- arXiv 2612.06106 reports migrations that passed local tests but failed against an older or different peer. In
  response, a family with `legacy_data: true` must now include a solution that drops the old support, and its tests
  must reject it. This covers old data in our two such families; none of ours yet tests an older peer.

## P3 pilot and training trial (2026-12-08)

Writer and teacher: `openai/gpt-oss-120b` on Nebius.

| Gate | Needed | Got |
|---|---|---|
| Modules kept after tests | >= 60% | 158 of 210 (75%) |
| Teacher answers verified | >= 30% | 352 of 474 (74%) |
| Label errors in 30 sampled modules | 0 | 0 (cryptography lines read, not whole files) |

- Verified answers by role: signature 124/135, no_change 131/132, key_agreement 35/57, key_transport 42/99,
  mixed 20/51. `hk_key_files` has none.
- Most common rejection: `hpke` imported from `primitives.asymmetric` (34 answers).
- Built from the pilot: 108 training rows, 22 DPO pairs, 60 seen-family items. 3 rows exceed `max_length` 4096.
- Exam modules: 233 from the 10 eval families (`mx_medical_courier` only 10).
- Training trial: 20 steps, 8x H100, Halo 1.3.0, attention and expert LoRA, merged checkpoint saved (41.8 GB) to the
  Modal volume `halo-runs`. Loss 2.18 to 0.33 over 5 passes of 108 rows, which says nothing about quality.
  Scored below.

Scoring with `pqc/score_modal.py` (1x H100, Halo 1.3.0 image, transformers with eager attention, 30 items from the
10 eval families, 1 seed). Modal could not start Halo's vLLM image.

| Model | Pass rate | Migrate items | no_change items |
|---|---|---|---|
| gpt-oss-20b, native template, effort low (`results/base_gpu_eval_low.json`) | 10.0% (3/30) | 0/24 | 3/6 |
| 20-step trial checkpoint, training template (`results/trial-20steps_eval.json`) | 3.3% (1/30) | 0/24 | 1/6 |

The trial only shows that training, export, loading and scoring work. The two models are asked in different
formats, and 30 items with one seed cannot separate scores this close.

## Teacher prompt fixes (2026-12-08)

Rerun on the 20 pilot modules that had no verified answer (60 answers) and, to catch side effects, on the 19
key-agreement modules (57 answers). Same teacher model and settings; one draw each, so a few answers are noise.

| Teacher prompt | 20 dead modules | Key agreement |
|---|---|---|
| Pilot | 0/60 | 35/57 |
| + literal import lines, "ephemeral encryption is key_transport" | 31/60 (14 modules) | 25/57 |
| + literal import lines, both exchange roles defined (**kept**) | 28/60 (15 modules) | 28/57 |

The invented `hpke` and `mlkem` import paths are gone. Labelling transport against agreement is still unstable: each
wording moves the errors from one role to the other. Most remaining failures are behaviour tests and the size rule.
`max_length` is 6144 (longest pilot row 4434 tokens).

**Role hint (adopted).** For modules to migrate, the teacher is now told which roles the grader expects; the training
row never carries it. Dead modules: 30/60 (12 modules), label errors 2. Key agreement: 30/57, then 33/57 after
rewording the import instruction, which some answers had copied into code comments. Key agreement is still at about
the pilot level (35/57); its remaining failures are tests, size and format.

## Secret logging in teacher answers (2026-12-08)

Verified pilot answers passed every test while some wrote private keys, seeds or shared secrets to debug logs, in
hex. Data generation and the dataset build now reject an answer whose code passes a secret-named value to `print` or a
logger, and the teacher is told not to. The check goes by variable names, so it is not exhaustive. Exam grading is
unchanged. The 20-step trial model was trained on pilot rows that included such answers; it is not used further.

## Data generation: small and full runs (2026-12-09)

`openai/gpt-oss-120b` on Nebius, from `work` at d5771ae9. Numbers are the teammates' own, from their notes files.

| | Modules kept | Answers verified | Cost |
|---|---|---|---|
| Raveesh Kumar, small run (shard 1/2, 105 asked) | 74 (70%) | 160 of 222 (72%) | tokens only: 1.35M |
| Sarthak Jain, small run (shard 2/2, 100 asked) | 56 (56%) | 138 of 168 (82%) | |
| Sarthak Jain, full run (`--modules 1500`) | 685 in all | 1,701 of 2,055 (83%); 651 modules solved | $5.09 with VAT, 11.9M tokens |

`kt_b_handover` kept nothing: the pipeline accepted only top-level functions, so a contract naming a class was always
rejected. Fixed afterwards; the scenario needs a rerun.

Raveesh Kumar's reference check: the card says decapsulate never raises, but it raises ValueError on a wrong-length ciphertext; the
card omits the 255-byte limit on an ML-DSA context. Sarthak Jain's rules check against FIPS 203 and 204: no mismatch.

## Training run 1 (2026-12-09)

Halo 1.3.0, LoRA on attention and experts (r=64), 8x H100, expert parallelism 8. Data: `pqc/data/built/train.jsonl`,
built from Raveesh Kumar's and Sarthak Jain's verified answers (1,357 modules, 1,185 after near-copy removal, 795 after balancing): 1,759 rows,
of which 264 are everyday chat (15%), 3.56M tokens. 2 epochs, 72 steps, learning rate 1e-4, packing on.

| | |
|---|---|
| Wall time, start to finish | about 7 minutes (16:20 to 16:27 IST), of which training 268.6 s |
| Eval loss | 0.2261 at step 50, 0.2217 at step 72 (2% of rows held out; not the exam) |
| Last training loss logged | 0.2246 (average over the run 0.5095) |
| Checkpoint | `halo-runs` volume, `checkpoints/pqc-gptoss-20b-full1`, merged, 41.8 GB |
| Cost | estimated about $3.7 (7 minutes at about $32 an hour); Modal's billing page lags, to be read later |

Loss curve (logged every 5 steps; per-token loss on the assistant reply only):

| Step | 5 | 10 | 15 | 20 | 25 | 30 | 35 | 40 | 45 | 50 | 55 | 60 | 65 | 70 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Loss | 2.54 | 1.15 | 0.48 | 0.38 | 0.33 | 0.32 | 0.33 | 0.25 | 0.25 | 0.23 | 0.29 | 0.25 | 0.25 | 0.22 |
| Token accuracy | 0.60 | 0.78 | 0.88 | 0.90 | 0.91 | 0.91 | 0.90 | 0.93 | 0.92 | 0.93 | 0.91 | 0.92 | 0.92 | 0.93 |

Gradient norm fell from 5.5 to 0.16. The loss is flat after about step 40 and the held-out loss (0.2217) matches the
training loss, so there is no sign of overfitting. The held-out 2% is random rows from the same scenarios, so it
says little about unseen scenarios. Epoch boundary at step 36.

Not yet scored on the exam, so there is no evidence yet that the model improved. Loss only shows it fit the data.

### First score of training run 1 (2026-12-09)

**Correction:** the 24 'other hard' items come from eight TRAINING families (`hd_old_data`, `hf_wire_format`,
`hk_key_files`, `hl_service_module`, `hp_signed_exchange`, `kt_ballot_box`, `sig_audit_chain`, `sig_package_release`), so
the model has trained on variations of those scenarios. Only the 30 easy items (10 eval families, never trained on)
are an unseen test: **50.0% trained, against 5.6% untrained without docs and 56.7% with docs**. The 53.7% overall and
the 58.3% on the extra items below mix seen and unseen scenarios and should not be quoted as exam results.

Trained checkpoint on 54 items (the 30 easy eval-family items and 24 more from the hard set), one attempt each, on 1x
H100 with the training template, about 9 minutes. `results/full1_optionA.json`. The untrained comparison uses the
earlier OpenRouter runs (medium effort), on the 45 of these items they covered.

| | Trained | Untrained, no docs | Untrained, with card and rules |
|---|---|---|---|
| All items | 53.7% (54) | 3.7% (45) | 51.9% (45) |
| Easy 30 | 50.0% | 5.6% | 56.7% |
| Other hard items | 58.3% | 0.0% | 42.2% |

By kind (trained / untrained no docs / untrained with docs): signature 100 / 0 / 92; no_change 100 / 28 / 100;
key_agreement 17 / 0 / 22; mixed 17 / 0 / 28; **key_transport 7 / 0 / 22**.

- Training adds about 50 points over the untrained model with no documentation, which is the comparison the
  competition makes. It does not beat the untrained model given the documentation (53.7% against 51.9%, within noise).
- Key transport is the weak spot: 12 of 18 answers failed the hidden tests, 3 more had a wrong label. It is worse than
  the untrained model with documentation. Key agreement and mixed are also at 17%.
- No answer was truncated; 6 were rejected as too long (key agreement 3, mixed 3).
- One attempt on 54 items: a difference of a few points is noise. Cost of the scoring job about $1.

## Training run 2 (2026-12-09)

Same settings as run 1 (2 epochs, LoRA r=64, learning rate 1e-4), new data: the teacher re-answered four key-transport
families with a pitfalls list (`datagen/prompts/gotchas.txt`) and a fix for U+2011 hyphens in bytes literals. 217 of 552
answers verified (`hk_key_files` 1 -> 27 of 43 modules solved, `kt_b_handover` 15 -> 29, `kt_b_runbook` 19 -> 34,
`kt_c_mortgage` still 0 of 29). Set: 2,201 rows (1,871 domain, 330 chat), 991 modules, 4.57M tokens, 92 steps, 281 s of
training, held-out loss 0.2146 then 0.2040, estimated cost about $4. Checkpoint `pqc-gptoss-20b-full2/checkpoint-92`.

Scored on the same 54 items, one attempt (`results/full2_optionA.json`, about 11 minutes, about $1):

| | Run 1 | Run 2 |
|---|---|---|
| Unseen scenarios (30 eval-family items) | 50.0% | **56.7%** |
| Seen-family hard items (24, not a fair test) | 58.3% | 62.5% |
| Key transport, unseen (9) | 11.1% | **44.4%** |
| Key agreement, unseen (6) | 16.7% | 16.7% |
| Mixed, unseen (3) | 33.3% | 0.0% |
| Signature (6), no change (6), unseen | 100% | 100% |

For reference the untrained model scores 5.6% on the unseen 30 without documentation and 56.7% with the card and rules.
Five items went from failing to passing and two the other way (`ka_meter_reading-1`, `mx_medical_courier-3`). Eight
answers were rejected as too long (more than twice the legacy length plus 30 lines): key transport 4, key agreement 2,
mixed 2. One attempt on 30 unseen items: a change of two items is within noise; the key-transport gain (1 to 4 of 9)
is the one the new data was aimed at.

## Length limit raised to three times (2026-12-09)

The grader rejected a migrated module of more than twice the legacy line count plus 30 (`eval/grade.py`, step `size`).
Of the 14 answers of runs 1 and 2 rejected there, 5 passed their tests when run in the sandbox. The limit is now three
times the legacy count plus 30; `check_family.py` and the family test still hold the reference solutions to twice.

Saved answers re-graded under the new limit (answers inside it that were rejected only for size were run in the sandbox;
nothing was regenerated), unseen 30 eval-family items, one attempt, medium effort for the untrained model:

| | Before | After |
|---|---|---|
| Run 1 | 50.0% | 56.7% |
| Run 2 | 56.7% | **60.0%** |
| Untrained, no docs | 5.6% | 5.6% |
| Untrained, with card and rules | 56.7% | 56.7% |

On the 33 hard items the untrained model with documentation gained 1 answer (7 were inside the new limit).

- The change helps the trained models more than the untrained one, because they write longer migrations (they keep
  old read paths beside the hybrid code). That is a real difference in style, not an inflation of one side.
- A longer module is a looser guard against padding. Pass or fail still rests on the hidden tests, so a padded answer
  that fails them still fails.
- The limit was changed after seeing results: the scores before and after are both given, and the final exam scores
  must all use the new rule. Earlier files in `results/` were graded under the old rule.
- Scores on 30 items from one attempt: 60.0% against 56.7% is one item.

## Run 2 on the 222-item exam (2026-12-09)

`exam.jsonl` is now 222 items over 19 families: our 10 (130 items) and Sachin Pandey's 9 (92 items), 39 hand-written and at most
10 generated per family; sha256 23f17199...f9f7. Run 2 (`checkpoint-92`) scored once, 3-times length limit, 20 minutes of
generation plus grading, about $3 (`results/full2_exam222.json`).

| | Pass rate |
|---|---|
| All 222 | **67.1%** (149) |
| Our 10 families | 70.8% (92 of 130) |
| Sachin Pandey's 9 families | 62.0% (57 of 92) |
| No change | 100% (48 of 48) |
| Mixed | 87.5% (21 of 24) |
| Key agreement | 73.1% (19 of 26) |
| Signature | 71.4% (45 of 63): ours 26 of 26, Sachin Pandey's 19 of 37 |
| Key transport | **26.2%** (16 of 61): ours 9 of 39, Sachin Pandey's 7 of 22 |

Failures: 65 at the hidden tests, 7 at the static check, 1 label. Key transport is the weak kind on both sets of
families. `kt_escrow_service` 0 of 13, `kt_a_dispatch_round` 1 of 11, `kt_legal_hold` 2 of 13, `sig_a_chart_archive` 0 of 7.
Sachin Pandey's signature families are well below ours (`sig_a_banking_ledger` 4 of 11, `sig_a_voice_preset_rollout_a` 4 of 8),
which is the independent check working. Sachin Pandey's side saw our training data when writing; see the disclosure item.

## Training run 3: three epochs (2026-12-09)

Only change from run 2: `num_train_epochs` 3 instead of 2 (same 2,201 rows, same settings; `--epochs` option in
`train_modal.py`). 138 steps, 349 s, training about $5; held-out loss 0.2123, 0.1984, 0.1976 (run 2: 0.2146, 0.2040).
Checkpoint `pqc-gptoss-20b-full3-3ep/checkpoint-138`. Scored once on the 222-item exam (`results/full3_exam222.json`).

| | Run 2 (2 epochs) | Run 3 (3 epochs) |
|---|---|---|
| All 222 | 67.1% (149) | **68.9%** (153) |
| Our 10 families | 70.8% | 72.3% |
| Sachin Pandey's 9 families | 62.0% | 64.1% |
| Key transport | 26.2% (16 of 61) | **39.3%** (24 of 61) |
| Key agreement | 73.1% | **88.5%** (23 of 26) |
| Mixed | 87.5% (21 of 24) | **62.5%** (15 of 24) |
| Signature | 71.4% | 68.3% |
| No change | 100% | 100% |

Against run 2, 23 items went from failing to passing and 19 the other way: a net gain of 4 items on 222, which is within
the noise of one attempt. The key-transport gain (+8) and the mixed loss (-6) are the sizeable moves. Static failures
fell from 7 to 4.

## Training run 4: more key-transport data (2026-12-10)

Data round: 193 new modules for 9 key-transport and 3 mixed training families (139 and 54), the teacher migrated each
four times with the pitfalls list: 479 answers verified (4.2M tokens, about $1). The set builder holds key transport to
25% of the rows, so a plain rebuild gave 511 key-transport rows (from 455); the shares were changed to key transport
.32, signature .22, key agreement .15, mixed .11, no change .20 (`built3b`): 2,500 rows, key transport 669, mixed 229,
signature 481, key agreement 294, no change 452. Same settings as run 2 (2 epochs). The first attempt trained to the
last step and then failed at the checkpoint save (`NCCL Error 1: unhandled cuda error` in the gathered save; no weights
written; about $4 lost); the retry saved normally (108 steps, 298 s, held-out loss 0.1635). Scored once on the 222 exam
(`results/full4_exam222.json`).

| | Run 2 (2 ep) | Run 3 (3 ep) | **Run 4 (more kt data, 2 ep)** |
|---|---|---|---|
| All 222 | 67.1% | **68.9%** | 64.4% (143) |
| Our 10 / Sachin Pandey's 9 | 70.8% / 62.0% | 72.3% / 64.1% | 68.5% / 58.7% |
| Key transport | 26.2% | **39.3%** | 32.8% (20 of 61) |
| Key agreement | 73.1% | **88.5%** | 65.4% (17 of 26) |
| Mixed | **87.5%** | 62.5% | 66.7% (16 of 24) |
| Signature | **71.4%** | 68.3% | 66.7% (42 of 63) |
| No change | 100% | 100% | 100% |

Against run 2, 16 items improved and 22 got worse. Key transport rose on our families (9 to 13 of 39) and not on Sachin Pandey's
(7 of 22, as run 2); `kt_escrow_service` is still 0 of 13. Reading: 214 more key-transport rows did not move the
exam beyond what one-attempt noise allows (runs differ by 2 to 6 points with no change in the method), and the changed
mix cost key agreement and signature. Run 3 remains the best score so far.

## How noisy is one scoring? Run 3 scored twice (2026-12-10)

The same checkpoint (run 3, 3 epochs), the same 222 items, sampling seed 0 then seed 1 (`results/full3_exam222.json`,
`results/full3_exam222_seed1.json`; about $3 each).

| | Seed 0 | Seed 1 |
|---|---|---|
| All 222 | 68.9% (153) | 66.2% (147) |
| Our 10 / Sachin Pandey's 9 | 72.3% / 64.1% | 71.5% / 58.7% |
| Key transport | 39.3% (24 of 61) | 32.8% (20) |
| Key agreement | 88.5% (23 of 26) | 73.1% (19) |
| Mixed | 62.5% (15 of 24) | 62.5% (15) |
| Signature | 68.3% (43 of 63) | 71.4% (45) |
| No change | 100% | 100% |

46 of 222 items changed between the two attempts (20 up, 26 down), 21%. The overall score moved 2.7 points with nothing
changed but the seed, and by kind up to 15 points on key agreement (26 items). So:

- The differences between runs 2 (67.1%), 3 (68.9% and 66.2%) and 4 (64.4%) are within what one scoring cannot resolve.
  Three epochs against two, and the extra key-transport data, are not shown to differ in overall score.
- Mixed was 15 of 24 on both attempts of run 3 and 16 of 24 on run 4, against 21 of 24 on one attempt of run 2:
  the only difference that held on repeat. Run 2 has been scored once, so its 21 is not yet known to repeat.
- A plan from here: pick the checkpoint by more than one attempt, and report the exam with its spread
  (about plus or minus 3 points overall) instead of a single number.

## Untrained and trained on the same 30 items (2026-12-10)

The 30 hand-written modules of the ten original exam scenarios are inside the 222-item exam. Untrained numbers are the
earlier baseline (`results/exam_gpt-oss-20b_{plain,card_rules}.json`, three seeds, two reasoning settings, graded with
the 3-times length limit, unchanged by it); trained numbers are the same items from the 222-item runs.

| | Pass rate on the 30 |
|---|---|
| Untrained, no help: low / medium | 14.4% / 5.6% |
| Untrained with API reference and rules: low / medium | 33.3% / 56.7% |
| Run 2 (2 epochs) | 80.0% |
| Run 3 seed 0 / seed 1 | 76.7% / 70.0% |
| Run 4 | 70.0% |

Trained models are above the best untrained setting by 13 to 23 points. The same 2-epoch model scored 60% (after the
length re-grade) on these 30 in the earlier 54-item scoring and 80% here, so one scoring on 30 items spreads about 10
points; the comparison is clear in direction and rough in size. The untrained model on the full 222 items is handed to
the team (plain: Sachin Pandey; with reference: Sarthak Jain).

## Untrained baselines on the 222-item exam (2026-12-10)

`openai/gpt-oss-20b` on OpenRouter, native template, 222 items, three seeds, reasoning low and medium (1,332 answers per
row), graded with the 3-times length limit. Files: `results/base222_{plain,docs}.json`. Cost $0.46 and $0.52.

| | All | Our 10 | Sachin Pandey's 9 | Key transport | Key agreement | Mixed | Signature | No change |
|---|---|---|---|---|---|---|---|---|
| No help, low | 12.3% | 10.8% | 14.5% | 0% | 0% | 0% | 0% | 56.9% |
| No help, medium | 9.8% | 8.2% | 12.0% | 0% | 0% | 0% | 0% | 45.1% |
| With API reference and rules, low | 36.6% | 36.4% | 37.0% | 3.3% | 3.8% | 6.9% | 56.1% | 86.1% |
| With API reference and rules, medium | 53.2% | 55.9% | 49.3% | 29.0% | 34.6% | 30.6% | 58.7% | 97.9% |
| **Ours, run 3** (seed 0 / seed 1) | 68.9% / 66.2% | 72.3% / 71.5% | 64.1% / 58.7% | 39% / 33% | 88% / 73% | 63% / 63% | 68% / 71% | 100% |

The trained model is 13 to 16 points above the untrained model given the reference at its best setting, and about 55
above the untrained model with no help. Untrained without help it also changes code that needed no change in 43% to 55%
of cases; ours did not once. Six answers of the plain run and eight of the with-reference run (all at medium effort) were cut off at the token limit.

## Other models, untrained (2026-12-09)

Does another model make a better base than gpt-oss-20b? Each model was scored untrained through OpenRouter, effort
medium, on the 30 eval-family items (easy) and the 33 hard items (3 attempts each; Muse Spark Open 1), with no
documentation and with the reference card and rules. Code ran in the Modal sandbox. Files: `results/models/`.
Pass rate in percent.

| Model | Easy, no docs | Easy, docs | Hard, no docs | Hard, docs | Cost |
|---|---|---|---|---|---|
| Muse Spark Open (816B) | not run | 80.0 | not run | 69.7 | $0.88 |
| Ministral 14B | 3.3 | 43.3 | 0.0 | 46.5 | $0.10 |
| gpt-oss-20b (ours, earlier runs) | 5.6 | 56.7 | 0.0 | 42.2 | |
| Inkling-2-Mini | 3.3 | 13.3 | 2.0 | 25.3 | $0.26 |
| Nemotron 3.5 Lightning | 0.0 | 0.0 | 0.0 | 0.0 | $0.33 |
| Gemma 4 26B-A4B | 16.7 | not run | 3.0 | not run | $0.23 |

- No model does the task without documentation: 6% or less everywhere, except Gemma 4 26B at 16.7% on the easy items (see its row; it was stopped before its documentation runs).
- gpt-oss-20b is ahead of Ministral 14B on the easy items with documentation (56.7% against 43.3%) but behind on the hard ones (42.2% against 46.5%); only Muse Spark Open, about 40 times larger and 10 times dearer
  to run, is clearly ahead. Its weakest kinds are key transport (56% easy, 40% hard) and key agreement (67% easy).
- **Nemotron's 0% is not a measure of the model.** All 30 easy answers were empty and 19 hit the 8,192-token limit, so it
  appears to spend its whole allowance thinking. Not rerun with a larger limit.
- **Inkling-2-Mini is probably undersold:** 24 of 30 easy answers did not parse as our JSON format. Not investigated.
- Gemma 4 26B-A4B was stopped after its two no-documentation runs (about 25 minutes were left): Ratul Shashank stopped it to
  save time. Without documentation it has the best easy score here, but 37 of 99 hard answers hit the token limit.
- The earlier gpt-oss-20b numbers were not rerun in the same session, and a few items is noise. Total spend on these runs
  about $1.80, under the $3 limit. No model other than gpt-oss-20b is trained: that would change the track.

## The easy 30 and the unseen hard 9 on the 222-item exam (2026-12-10)

Computed from the saved scoring files, no new run. The easy 30 are the 30 hand-written modules of the ten of Ratul Shashank's
scenarios (`family_items(split="eval")`). The hard items are those of the families marked `hard` in their scenario
file: 33 items, of which 24 belong to scenarios we trained on. The unseen hard 9 are the items of the three hard
scenarios in the eval split: `kt_escrow_service`, `kt_legal_hold` and `sig_badge_access`. Pass rates, one seed per
scoring for ours; three seeds for the untrained rows.

| Model | Easy 30 | Hard 9 (unseen) |
|---|---|---|
| Run 2 (2 epochs) | 80.0% | 44.4% |
| Run 3 (3 epochs), seed 0 / seed 1 | 76.7% / 70.0% | 44.4% / 55.6% |
| gpt-oss-20b, no help, low / medium | 12.2% / 5.6% | 0.0% / 0.0% |
| gpt-oss-20b, reference and rules, low / medium | 37.8% / 58.9% | 33.3% / 33.3% |

Source files: `results/full2_exam222.json`, `full3_exam222.json`, `full3_exam222_seed1.json`, `base222_plain.json`,
`base222_docs.json`. Nine items, so one item moves a score by 11 points.

## Untrained baselines on the exam families (2026-12-08)

`openai/gpt-oss-20b` on OpenRouter, native template, 30 items from the 10 eval families, three seeds (90 answers per
row), code run in the Modal sandbox. Files: `results/exam_gpt-oss-20b_{plain,card,card_rules}.json`.

| System prompt | Effort | Pass rate | signature | mixed | key_agreement | key_transport | no_change | Unscored |
|---|---|---|---|---|---|---|---|---|
| Student prompt | low | 14.4% | 0.0% | 0.0% | 0.0% | 0.0% | 72.2% | 0 |
| Student prompt | medium | 5.6% | 0.0% | 0.0% | 0.0% | 0.0% | 27.8% | 0 |
| + API card | low | 41.1% | 100.0% | 0.0% | 27.8% | 7.4% | 66.7% | 0 |
| + API card | medium | 54.4% | 94.4% | 77.8% | 55.6% | 29.6% | 38.9% | 0 |
| + API card and rules | low | 33.3% | 77.8% | 0.0% | 0.0% | 0.0% | 88.9% | 0 |
| + API card and rules | medium | 56.7% | 94.4% | 55.6% | 22.2% | 25.9% | 100.0% | 0 |

The bar for the fine-tuned model is the best untrained row: **56.7%** (+ API card and rules, medium). Seeds of one
item are not independent, so 30 items give a wide margin. These are OpenRouter providers with the native template;
the trained model is scored on our own GPU with the training template, so compare with care.

Cost: OpenRouter $0.149; Modal sandbox small.

## P3 onwards

Not started.

## The exam without `sig_a_chart_archive`: 215 items (2026-12-10)

The test of `sig_a_chart_archive` (7 items) passes the new public key under the dictionary name `mldsa65-v2`, which the
contract and the old code never mention. Our models passed 0 of 28 attempts and the untrained model with the reference
0 of 21. We dropped the scenario and regraded every saved result from its stored verdicts, with no model run
(`pqc/regrade.py`; originals untouched; the regraded copies are left out of the published repository for size, and `pqc/regrade.py` rebuilds them). `pqc/exam.jsonl` is now 215 items over 18
scenarios (our 10: 130 items; Sachin Pandey's 8: 85), sha256 `b6a00a09652aec9c...`. This was decided after seeing results. No model
passed those items, so removing them raises the higher scores more: our lead grows by about half a point.

| Model | All 215 | Our 10 | Sachin Pandey's 8 | Key transport | Key agreement | Mixed | Signature | No change |
|---|---|---|---|---|---|---|---|---|
| Untrained, no help, low / medium | 12.7 / 10.1 | 10.8 / 8.2 | 15.7 / 12.9 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 57 / 45 |
| Untrained, reference and rules, low / medium | 37.8 / 54.9 | 36.4 / 55.9 | 40.0 / 53.3 | 3.3 / 29.0 | 3.8 / 34.6 | 6.9 / 30.6 | 63.1 / 66.1 | 86 / 98 |
| Run 2 (2 epochs) | 69.3 | 70.8 | 67.1 | 26.2 | 73.1 | 87.5 | 80.4 | 100 |
| **Run 3, seed 0** | 71.2 | 72.3 | 69.4 | 39.3 | 88.5 | 62.5 | 76.8 | 100 |
| **Run 3, seed 1** | 68.4 | 71.5 | 63.5 | 32.8 | 73.1 | 62.5 | 80.4 | 100 |
| **Run 3, seed 2** (third scoring, Ratul Shashank's Modal) | 71.2 | 75.4 | 64.7 | 36.1 | 76.9 | 70.8 | 82.1 | 100 |
| Run 4 (more key-transport data) | 66.5 | 68.5 | 63.5 | 32.8 | 65.4 | 66.7 | 75.0 | 100 |
| DPO on run 3 (371 teacher pairs) | 72.1 | 73.1 | 70.6 | 36.1 | 88.5 | 70.8 | 80.4 | 100 |

Run 3's three scorings average 70.2% (453 of 645 answers); any two differ on 38 to 46 of 215 items. 118 items pass in all three, 34 in none.

**DPO** (`pqc-gptoss-20b-dpo2`, `competition/pqc-dpo.yaml`, `pqc/dpo_modal.py`): LoRA on attention and experts, beta 0.1,
learning rate 5e-6, 44 steps (2 epochs of 371 pairs), 8x H100, about 3 minutes of training. Held-out reward accuracy 100%,
margin 2.56, so the pairs are easy to tell apart. Scored once: 72.1%, inside the 68.4 to 71.2 spread of run 3 alone.
Not adopted. A first launch failed in two minutes because `merge_expert_lora_on_save` needs expert LoRA targets; the
earlier launcher failures came from the container not finding `train_modal`.

**Mixed, run 2 against run 3:** 24 items from two scenarios (`mx_medical_courier`, 13; `mx_a_depot_handoff_a`, 11), 4.2 points
each. Two items pass in run 2 and fail in every run-3 and DPO scoring; the other differences are items that flip between
scorings of the same model. No cause beyond sample size has been shown.

## Slip check on the exam (2026-12-10)

Run 3 and the untrained model re-scored with `--tries 2` on the 215-item exam, three seeds, 645 answers per setting:
an answer that uses an undefined name or does not parse is asked again, up to twice. Only slipped answers were
regenerated, and only replaced answers were re-graded (`pqc/retry_slips.py`). Files: `results/run3_slipcheck.json`,
`results/base_plain_slipcheck.json`, `results/base_docs_slipcheck.json`.

| | Without the slip check | With it |
|---|---|---|
| Run 3, whole exam | 70.2% (453) | **73.0% (471)**; seeds 74.4 / 71.6 / 73.0 |
| Run 3, modules that need migrating | 61.7% (309 of 501) | 65.3% (327 of 501) |
| Run 3, key transport / key agreement / mixed / signature | 36.1 / 79.5 / 65.3 / 79.8% | 41.0 / 80.8 / 75.0 / 80.4% |
| Untrained, no help, low / medium | 12.7% / 10.1% | 12.7% / 10.1% (64 answers replaced, none passed) |
| Untrained, reference and rules, low / medium | 37.8% / 54.9% | 39.4% / 56.3% |

Run 3: 44 slipped answers, 42 replaced, 19 of those now pass; 18 verdicts improved and none got worse. The retry is part
of the system, not of the model, and the untrained model got the same retries. Cost: about $1 of Modal for Run 3
(estimated, not read from billing) and $0.08 of OpenRouter for the untrained model.
