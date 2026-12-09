# Run log

| Date (IST) | Job | Cost | Result | Decision |
|---|---|---|---|---|
| 2026-12-07 | Reference card and unit tests, local, cryptography 50.0.1 | $0 | all pass | start families |
| 2026-12-07 | Key checks (HF, OpenRouter, Nebius) and one tiny completion each on OpenRouter and Nebius | <$0.001 (195 tokens) | all pass | proceed |
| 2026-12-07 | Modal CPU smoke test (`pqc/modal_smoke.py`, app ap-Mpo3mMeL6HQrQbC9MjO01o), no GPU | not measured; seconds of 1 CPU | card ok, 15 tests pass | proceed |
| 2026-12-07 | Unit tests, local, hand-written code | $0 | 17 pass | proceed |
| 2026-12-07 | Modal sandbox self-check (app ap-GY4z1Fw3Rogf4nSFT6E3ay), 5 CPU containers | billing shows $0.00 so far | 5/5 pass | use for model-written code |
| 2026-12-07 | P0 gate: reference card on cryptography 50.0.1, keys load from .env | $0 | pass | next: P1 |
| 2026-12-07 | P1 probe: gpt-oss-20b on OpenRouter, 30 items from the 10 P1 families, efforts low and medium, 1 seed, native template; code run in the Modal sandbox (results/probe_gpt-oss-20b.json) | $0.0087 + $0.0001 smoke | pass rate low 16.7%, medium 13.3%; migrate items 0/48 | GO (gate: <= 60%) |

P1 deviations from the brief: the student prompt now lists the allowed `role` values; max_tokens 8192
(reasoning shares the budget); the grader does not yet restrict finding roles per family.
| 2026-12-07 | In-context baselines: same probe with the API card, then card + rules, in the system prompt | $0.0088 + $0.0091 | pass rate low/medium: card 60.0/80.0%, card+rules 53.3/56.7% | revisit task difficulty and the size rule before P2 |
| 2026-12-07 | Hard test: 15 items, 3 seeds, low and medium; student prompt, + card, + card and rules | OpenRouter $0.090, Modal <$0.01 (OpenRouter total used $0.113 of $15) | best pass rate 44.4% (code only 48.9%) | propose building P2 around hard cases |
| 2026-12-07 | P2: 25 new families, 40 total (30 train / 10 eval), split fixed | $0 | gate passed in unit tests | P3 pilot generation |
| 2026-12-07 | Pipeline trial: 6 families, gpt-oss-120b on OpenRouter as writer and teacher | OpenRouter $0.031, Modal small | 14/18 modules kept, 20/28 answers verified | 200-module pilot after model and budget approval |
| 2026-12-07 | Seed scan of PCAMD inside Modal (no code returned) | Modal CPU, small | 24,303 .py, 282 use public-key cryptography, 84 distinct of 20-150 lines | idea cards for B and C (SEEDS.md) |
| 2026-12-08 | Related-work dataset (DOI 10.21950/7GK4MJ): two tries to read it inside Modal | Modal CPU, small | host returned an anti-bot page; nothing obtained | not used |
| 2026-12-08 | Pilot on Nebius, gpt-oss-120b: 210 modules, 474 teacher answers | about 2.55M tokens, estimated $1 (Nebius reports no dollars) | 158 kept, 352 verified | P3 gates pass |
| 2026-12-08 | Exam modules, 10 eval families, same model | about 0.76M tokens, estimated $0.35 | 233 kept | add A's families later |
| 2026-12-08 | UltraChat sample, CPU config checks, model cached on the volume (Modal CPU) | small | 450 chats; config parses | start GPU trial |
| 2026-12-08 | Training trial, 20 steps on 8x H100 (`pqc/train_modal.py`) | not measured; estimated under $5 | completed, merged checkpoint saved | next: load and score it |
| 2026-12-08 | Scoring on 1x H100: trial checkpoint and untrained model, plus two failed starts | not measured; estimated under $3 | 3.3% and 10.0% of 30 eval items | pipeline proven; full data next |

- 2026-12-08: base model through the new shared generation, batch 32, 30 eval items, one seed, 1x H100: 364 s in all (load, generation, sandbox grading), pass rate 10% as before. Under $0.50 of Modal by list price; a first attempt failed on a path bug before loading the model. `results/base_batch32_eval_low.json`.
- 2026-12-08: teacher prompt tests on Nebius gpt-oss-120b, six runs of 57 to 60 answers, about 2.1M tokens (estimate under $1; Nebius reports no dollars). Results in RESULTS.md.
- 2026-12-08: 20-step trial checkpoint through the shared batch-32 generation, 30 items, 1 seed, 1x H100: 3.3% as before, 2 truncated. `results/trial-20steps_batch32_eval.json`. A first attempt failed on a Git Bash path rewrite (needs MSYS_NO_PATHCONV=1). Under $1 of Modal for both, estimated.
- 2026-12-08: role-hint tests, three more runs of 57 to 60 answers, about 1.1M tokens (estimate under $0.50).
- 2026-12-08: secret-logging check added; flags 16 of 352 verified pilot answers (no cost). test_families mx_medical_courier-1 failed once in the full run and passed 12 reruns: cause found: not the family test but the grader. Runs side by side failed each other because pytest looked into the shared temporary folder (29 of 120 failed at 12 at once on Windows). Fixed with --confcutdir; 0 of 240 on Windows and on Linux after. Scores from the Modal sandbox (one run per container) were not affected.
- 2026-12-08: audit before B and C generation. Added a token cap (--max-mtokens; Nebius reports no dollars, so --max-usd never stopped a Nebius run), --modules N (per-role module counts so key agreement and mixed, with 4 and 3 families, do not limit the balanced set: 1,728 modules asked for 1,200 balanced, against 2,460 at 60 per family), and unit tests over teammates' folders (splits, unique ids and domains, exam-vs-training near copies, tests on legacy and gold, broken solutions). 214 unit tests pass. No cost.
- 2026-12-08: classic Diffie-Hellman added to the key-agreement algorithms (no family used it; B's gap 4 is dropped in favour of this, pending the lead). First test: all 12 kept modules had an invented 1024 or 1536-bit 'prime', and tests still passed. Fixed: the model writes a placeholder, the pipeline fills in the RFC 3526 group 14 prime computed from its formula, and modules using dh without it are rejected. Rerun on the 4 training key-agreement families: 14 of 16 modules kept, 22 of 28 answers verified, all 14 modules solved, all primes correct. Nebius gpt-oss-120b, about 0.5M tokens for both runs, estimated under $0.50.
- 2026-12-08: untrained baselines on the exam families, 3 prompts x 2 efforts x 3 seeds (540 answers), OpenRouter $0.149. Best untrained: 56.7% (+ API card and rules, medium). Table in RESULTS.md.
- 2026-12-08: exam frozen as pqc/exam.jsonl (sha256 1bd124b8...3cc): 315 modules from the 10 eval families (30 hand-written, 285 generated), every item's own code passes its tests in the sandbox. 63 more mx_medical_courier modules generated first (Nebius, about 0.4M tokens, estimated under $0.30) so each kind has at least 40.
- 2026-12-08: public Halo image hopper-1.3.0 checked: cryptography 50.0.1 with mlkem, mldsa, hpke, pytest and yaml present; datasketch absent (only the data build uses it).
- 2026-12-08: dataset filters added for a fixed AEAD nonce and checks made with assert; no pilot answer has either (591 verified answers).
- 2026-12-08: first GPU run of the 315-item exam (documented baseline) ran out of memory on the longest modules at batch 32; the judges' rehearsal was stopped for the same reason. generate.py now halves the batch and carries on. Both restarted.
- 2026-12-08: documented baseline on 315 items stopped at 48 of 315 (about 9.5 min per 16 at medium effort, batch 16: it would have hit the 3-hour limit and lost everything). About 25 min of 1x H100, estimated under $2, no result. The judges' rehearsal was left running.
- 2026-12-08: full 315-item judges' rehearsal stopped by the lead before finishing (about 45 min of 1x H100, roughly $3, no result). Still to do: rehearse the command on a small set that includes the longest items.
- 2026-12-09: C's small run (shard 2/2, work d5771ae): 56 of 100 modules kept, 138 of 168 answers verified, 0.98M tokens. kt_b_handover kept 0 of 5: the pipeline accepted only top-level functions, so a contract naming a class was always rejected. Fixed locally, with a test over every training family.
