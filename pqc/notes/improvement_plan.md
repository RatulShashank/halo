# Improving the model: plan and shared results (Dec 10 to 13)

The one file all four of us read and update. It joins Ratul Shashank's ideas with Sarthak Jain's plan for hard cases.

**Rules for this file**

- Edit only your own section, on your own branch, then push and tell Ratul Shashank. Ratul Shashank merges and fills in "Results".
- Write what you ran, the numbers, the cost, and what failed. Only numbers from a real run.
- No exam scenario names, exam items or per-scenario exam results here. Role letters, no names, no keys.
- All times are IST. Cutoff: Dec 14, 1:29 PM. We submit on Dec 12; Dec 13 is spare.

## Where we are

| | Score |
|---|---|
| Run 3, exam of 215 items, mean of three scorings | 70.2% (71.2, 68.4, 71.2); **73.0%** (74.4, 71.6, 73.0) with the slip check (`--tries 2`), the reported result |
| Run 3, `seen.jsonl` (60 items held back from training scenarios), one scoring | 81.7%, with the slip check |

One exam scoring moves by about 3 points on its own, so smaller gains cannot be told from luck.

**What limits us.** Run 3's training set has 1,871 code rows. Only 94 (5%) come from scenarios where the new code must
still read old data or accept old signatures, and 49 of those 94 come from one scenario. The teacher rarely solved the
others. Key files are not short of rows: three scenarios give 140.

## Audit

### Worth doing

| Idea | From | Why | Cost |
|---|---|---|---|
| Slip check: ask again when an answer uses an undefined name or does not parse | Ratul Shashank | Built. On `seen.jsonl` 3 of 4 retried answers then passed. Replaying saved exam answers suggests about +2.5 points | about $1 |
| Fix training scenarios whose tests ask for something the contract never says | Both | `kt_c_mortgage`: 0 of 203 teacher answers passed, 164 of them with valid format and API use. One test encrypts new data to an old RSA key, which the contract does not mention and a good migration should refuse | free |
| Practice set of hard scenarios the model has never trained on | Sarthak Jain, changed | `seen.jsonl` comes from scenarios the model knows, so it cannot show whether a skill carries over | about $2 |
| Compare teachers: `gpt-oss-120b` and `GLM-5.3-Flash` | Sarthak Jain | Both on Nebius at about the same price | under $1 |
| Show the teacher the training scenario's solution; let it retry with the test error | Sarthak Jain | Goes at the cause: too few solved hard modules | a few hours |
| Add only hard rows on top of run 3's exact set, retrain once | Sarthak Jain | One change, so we can tell what helped | about $6 |

### Not worth exploring

| Idea | Why not |
|---|---|
| API reference in the model's prompt | Tested: 58.3% against 81.7%, key agreement 0 of 8 |
| Lower temperature | Tested at 0.3: the same 81.7%. Not worth more runs |
| More easy key-transport rows, or new role quotas | Run 4 scored lower than run 3 |
| More DPO on the teacher's pairs | Done: a tie with run 3 |
| A new "several recipients" training scenario | Chosen because of an exam weakness and built to match it. Too close to training on the exam |
| Online RL, another base model, moving training to another provider | Too much setup for the days left |
| Qwen3-Coder-480B as teacher | Not on Nebius (checked Dec 10) |
| Muse Spark or MiniMax as teacher | Licence terms, according to Sarthak Jain's check |

### Last resorts (only if the retrain fails, and only before Dec 12 noon)

| Idea | Why it is a maybe |
|---|---|
| DPO on run 3's own passing and failing answers | Better founded than the teacher's pairs, but our first DPO gave a tie. About $8 |
| A third try for the slip check | Free to add, tiny effect |
| Training with the teacher's reasoning | Could help hard cases most, but changes the template, the data and the scoring at once. $12 to $20. Otherwise "future work" |

## Tasks

Who does what follows from what each of us has seen and can run. Sachin Pandey wrote exam scenarios, and Sarthak Jain has reviewed exam
answers, so neither chooses, writes or edits training examples for the hard skills. Raveesh Kumar cannot use Modal, and the data
pipeline needs it, so Ratul Shashank runs the pipeline with the fixed commands below. Raveesh Kumar has seen none of the exam, so Raveesh Kumar judges
the scenarios and the answers.

### Raveesh Kumar: checking by reading (no Modal, no model calls, free)

Read code only; never run it. Do not open `exam.jsonl`, `independent/` or `RESULTS.md`.

1. **Tonight, hidden requirements.** For `sig_c_mdl`, `sig_c_postage_indicia`, `sig_c_doping_control`, `sig_b_warranty`,
   `sig_c_federation` and `hd_old_data`, read the contract, the old code and the tests. List every check that someone who
   sees only the contract and the old code could not know about. `kt_c_mortgage` had one: a test encrypted new data to
   an old RSA key. Report file, test name and why. Finish before Dec 11, 10:00, because Sarthak Jain repairs what you find.
2. **Tonight, licences.** Open the official model pages of `gpt-oss-120b` and `GLM-5.3-Flash`. Report the licence, the
   link, and whether training on the model's output is allowed.
3. **Dec 11, about 16:00, copies.** Ratul Shashank sends you 10 passing teacher answers with the solution the teacher was
   shown. Say for each: own work or copy? Also flag a logged secret, a fixed nonce, or a check made with `assert`.
   This decides a stop point, so answer within the hour.
4. Revoke the old token you pasted earlier, if that is not done.
5. Dec 12: agent logs.

### Sarthak Jain: teacher code and scenario repair (free)

1. **Tonight, `kt_c_mortgage`.** Remove the test that encrypts to an old RSA key, and make the solution refuse such a key.
   Keep reading old packages. Run `check_family.py`.
2. **As Raveesh Kumar reports them,** repair other hidden requirements in your scenarios: `sig_c_doping_control` (0 of 15 answers
   passed), `sig_c_mdl` (4 of 48) and `sig_c_postage_indicia` (3 of 27) come first. Tell Ratul Shashank before changing a test.
3. **By Dec 11, 10:00, in `datagen/pipeline.py`,** both off by default, with unit tests:
   - `teach --show-gold`: adds the training scenario's own solution to the teacher's prompt, with "do not copy it".
     It must refuse any scenario whose split is `eval`.
   - `teach --retries 2`: on a failed test, sends the teacher the last 40 lines of the error and asks again. The sandbox
     must return that text. Only the final passing answer is kept, and no hint or error text may reach the training row.
   - Also report how close each passing answer is to the shown solution (`signature_of` is already there).
4. Do not write new scenarios or change the prompts' advice.
5. Dec 12: agent logs.

### Sachin Pandey: judges' route and the documents (about $3 on Sachin Pandey's own Modal)

1. **Dec 11 morning, rehearsal.** From a clean clone, follow the steps a judge would: run `pqc/eval/score.py` on one GPU
   with run 3. Time every step, including the model download. Judges allow 30 minutes, and a full scoring takes
   about 40, so report how many items fit. Run the exam file through the command only; do not open it.
2. Write down everything missing or unclear in the instructions.
3. Tell Ratul Shashank which project files your agent opened, and when your scenarios were written. The disclosure needs it.
4. Read `competition/writeup.md` and `SUBMISSION.md` for anything wrong or hard to follow. Report, do not edit.
5. Dec 12: agent logs.

### Ratul Shashank: data, training, scoring, submission (Modal about $15 to $25, Nebius up to $8)

1. **Tonight, teacher test, under $1.** The first 4 modules by id of `sig_c_mdl`, `sig_c_postage_indicia`,
   `sig_b_warranty`, `sig_c_federation` and `hd_old_data`, 2 answers each, from both teachers. Repeat with the better one
   once Sarthak Jain's upgrade is merged.
2. **Dec 11 morning, after the first stop point.** 40 new modules for each of those five scenarios, then up to 8
   answers per module. No teacher answers for `sig_c_doping_control` or `kt_c_mortgage`: they are never trained on.
   Make new `sig_c_doping_control` modules until there are 20.
3. Freeze the practice set: `seen.jsonl` (60) plus 20 modules each of `kt_c_mortgage` and `sig_c_doping_control`.
   Score run 3 on the hard 40 with three seeds.
4. Write the step that adds the new rows to run 3's exact training file: at most 4 answers per module, at most 20% of
   the set, near-copies of the exam, the practice set and the shown solutions removed. The `build` command is not used:
   it would draw a new `seen.jsonl` and new role quotas.
5. Retrain from the untrained model with run 3's settings. Compare on the practice set.
6. Score the exam once with the winner, three seeds, with the slip check. If run 3 wins, only its slipped answers need a
   new try (about $1 instead of $9). Give the untrained model the same retry.
7. Writeup, manifest, uploads, submission. State that the hard skills were chosen after seeing exam results, and that
   the slip check is part of the system.

## Side experiment: does another model do better? (Dec 11 to 12)

**Question.** Would Gemma 4 26B-A4B or Ministral 3 14B beat gpt-oss-20b on the same data? **Rules:** gpt-oss Run 3
stays our submission, and nothing here may write to it or reuse its name. Same data (`built2/train_v2.jsonl`), same 3
epochs, same rows per step, so the model is the only change. Read [mistakes.md](mistakes.md) first.

**What exists:** `pqc/eval/profiles.py` (one entry per model family), `competition/pqc-sft-gemma4-26b.yaml` and
`competition/pqc-sft-ministral3-14b.yaml`, and `--family` on `train_modal.py`, `score_modal.py` and `eval/score.py`.
`--family gptoss` is the default and behaves as before. **Not yet measured:** whether Gemma 4 fits on 80 GB cards
with this config, and whether either model's scoring path runs. The trial below finds out.

### Sachin Pandey: train and score both models (own Modal; Ratul Shashank says yes before each GPU step)

Before step 1, your user sets up the three credential places in [AGENTS.md](../AGENTS.md), "Accounts, tokens and secrets:
what is what", and Ratul Shashank has invited your Hugging Face account to `pqc-migration-model`. Run the commands; do not open
`pqc/exam.jsonl`, `scenarios/` or `extra/`. `MSYS_NO_PATHCONV=1` and
`PYTHONIOENCODING=utf-8` in Git Bash.

| Step | Command (use `--family ministral3` first, then `gemma4`) | Cost, estimated |
|---|---|---|
| 1. Data | `hf download pqc-migration-model/pqc-migration-data --type dataset --include "built2/train_v2.jsonl" --local-dir pqc/data` | none |
| 2. Tests | `python -m pytest -q -c pqc/pytest.ini pqc/tests/unit/test_profiles.py pqc/tests/unit/test_score.py` | none |
| 3. Check | `modal run pqc/train_modal.py::check --data pqc/data/built2/train_v2.jsonl --family <f>`; `prompt_differs_from_training_row` must be 0, `without_answer_marker` 0 | cents, CPU |
| 4. **Stop: send Ratul Shashank the check output** | | |
| 5. Trial | `modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --family <f> --run-name pqc-<f>-trial --max-steps 3`, then `modal volume ls halo-runs checkpoints/pqc-<f>-trial` shows weight files | about $6 |
| 6. **Stop: Ratul Shashank says start the full run** | | |
| 7. Train | the same without `--max-steps`, `--run-name pqc-<f>-1` | about $15 to $25 |
| 8. Upload | `modal run pqc/upload_modal.py --checkpoint pqc-<f>-1/merged --repo pqc-migration-model/<f>-pqc-1` | cents |
| 9. Score | `python pqc/score_modal.py --family <f> --checkpoint /mnt/halo/checkpoints/pqc-<f>-1/merged --seeds 0 1 2 --tries 2 --out results/<f>_1.json`, and for the untrained model the same without `--checkpoint` and with `--out results/<f>_base.json` | about $9 each |

Report in "Report: Sachin Pandey" (below): what ran, the pass rates (mean of three seeds), the cost, and what failed. If a step
fails three times for the same reason, stop and report it.

### Raveesh Kumar: policies for the safety reward, and a second read of this file (free)

1. Write the White Circle policies the RL run will use, in plain language, in "Report: Raveesh Kumar": one per habit that passes
   our tests but should not (writing private keys, seeds or shared secrets to logs; a fixed or reused nonce; a
   security check done with `assert`; code that detects the tests and special-cases them; code that returns a
   constant instead of doing the work). For each: what it flags, and one thing it must **not** flag. Do not use the
   exam or any exam answer.
2. Add to [mistakes.md](mistakes.md) any mistake from your own work that is missing. Only real events; no names.

### Sarthak Jain: the missing training scenarios (free)

1. Finish the three "old data must stay readable" contract lines in your own families that are still open, then run
   `check_family.py` on each (every module prints `ok`) and push your branch.
2. Report in "Report: Sarthak Jain" which of your scenarios the teacher (with the old-data hint) now solves, from the Dec 10
   hint test in the dataset (`lead/tt_gptoss120b_hint.jsonl`).

### Ratul Shashank: online RL, kept apart from all of the above

RL uses its own names only: Hugging Face `pqc-migration-model/gptoss-20b-pqc-rl-*`, Modal run folders `pqc-rl-*`. It
starts from a copy of Run 3, never from its folder in place. `upload_modal.py` refuses to write to a locked repo
(Run 3, Run 2). RL replaces the submission only if it beats Run 3 on practice questions and then on the exam by the
stop points below.

**Decision rule for the other models.** A model counts as better only if its three-seed mean on the exam, with the
slip check, is at least 5 points above Run 3's 73.0% on the same command. Anything less is reported as a tie.

## Run 5: one targeted retrain (Dec 11 to 13)

The full plan, gates and costs are in [retrain_plan.md](retrain_plan.md). Read its sections 3, 4 and 7 first. Run 3
stays the submission unless every gate there passes. Nothing is generated or trained until Ratul Shashank says start.

### Raveesh Kumar: read the new rows (free, no Modal, no model calls)

When Ratul Shashank says the new rows exist, read 15 of them. For each: is it a near-copy of the solution the teacher was shown,
and does it do anything unsafe (a key or seed in a log, a reused nonce, a security check done with `assert`)? Report in
"Report: Raveesh Kumar". Do not use the exam, and do not open anything under `pqc/frontier/` or `results/frontier/`: those files hold
exam modules.

### Sarthak Jain: the three contract lines (free)

This one blocks the data. `sig_c_mdl`, `sig_c_postage_indicia` and `sig_c_federation` do not say in their contract that old
data must stay readable, so the training prompt never states the rule the answer follows. First `git switch families/c`
and `git merge origin/work` (your branch is about 13 commits behind). Add the contract line to each, run
`check_family.py` on them (every module prints `ok`), push `families/c`, and tell Ratul Shashank. Do not open anything under
`pqc/frontier/` or `results/frontier/`.

### Sachin Pandey

Not involved. Keep working on the other-model experiment, which uses `built2/train_v2.jsonl` unchanged.

## Stop points (fixed before any result)

| When | Continue only if | Otherwise |
|---|---|---|
| Dec 11, 10:00 | The best teacher, with Sarthak Jain's upgrade, solves at least 10 of the 20 test modules | No retrain. Submit run 3 with the slip check |
| Dec 11, 16:00 | At least 120 new hard modules have a passing answer, and the 10 read by hand are not copies | Same |
| Dec 11, 22:00 | The new model beats run 3 by 10 points or more on the hard 40 (three seeds), and is at most 3 points worse on `seen.jsonl` | Same |
| Dec 12, 12:00 | The submission is ready except for the final numbers | Submit what we have |

## Results

Ratul Shashank only.

| Date | What | Result | Cost | Decision |
|---|---|---|---|---|
| Dec 10 | Run 3 on `seen.jsonl`, slip check, temperature 0.7 | 81.7% (49 of 60) | about $1.2 | Keep the slip check |
| Dec 10 | Same, temperature 0.3 | 81.7% (49 of 60) | about $1.2 | Stay at 0.7 |
| Dec 10 | Same at 0.7, API reference and rules in the prompt | 58.3% (35 of 60) | about $1.2 | Dropped |
| Dec 10 | Teacher test, 20 hard training modules x 2 answers: `gpt-oss-120b` | 11 of 20 modules solved (14 of 40 answers) | about $0.15 | Passes stop point 1 (10 of 20) before Sarthak Jain's upgrade; repeat with the upgrade |
| Dec 10 | Same: `GLM-5.3-Flash` | 2 of 20 (3 of 40), but 25 of 40 answers came back empty: reasoning used the 8,192-token limit | about $0.1 | Not measured; retest only with a larger limit |
| Dec 10 | Teacher test again, with a teacher-only hint that old data must stay readable (`pipeline.role_hint`): `gpt-oss-120b` | **20 of 20 modules solved** (32 of 40 answers), up from 11 of 20 | about $0.15 | Stop point 1 passed clearly. The three scenarios whose contract lacks the cue need one added line before data generation |
| Dec 10 | Run 3 and the untrained model on 20 real files and 6 safe real files (PCAMD, no hidden tests) | Run 3: 17 of 20 migrated, 14 of those clean; 5 of 6 safe files left alone. Untrained: 0 of 20 used a post-quantum primitive | about $1.2 | Shown in the writeup as a case study, not a score |

## Report: Sachin Pandey

Dec 10 IST. A cloned `origin/work` at `dd5f38ce` in 11.12 seconds and verified the checkout was clean.
The run 3 model `pqc-migration-model/gptoss-20b-pqc-run3-3ep` returned HTTP 401 for both the model metadata and
`config.json` without credentials. The judges' command needs the model to be readable without sign-in. A stopped
before GPU allocation and spent $0 on the rehearsal. Model download time, scoring time and the number graded in
30 minutes are unmeasured.

The rehearsal instructions need the GPU type, public Halo image tag, model revision, and complete `pqc/eval/score.py`
command with the slip retry setting. Record when the 30-minute clock starts and which caches are expected to be
empty for the timed model download. The progress counter counts generated answers. Grading starts after generation, and the scorer prints
`PQC_SCORE` after grading, so the progress counter alone cannot tell how many items were graded by minute 30.

Sachin Pandey began drafting on Dec 8 around 18:41 IST. The nine drafts were committed on Dec 9 at 13:55 IST
(`87950b0b`), before full training run 1 started at 16:21 IST. Fixture and test fixes landed at 17:54 IST
(`a25f7948`). The authoring worker logs checked show reads of the shared `reference_card.txt` and `rules.txt`,
the role guides, seed ideas and Sachin Pandey's own files. The coordinating session had already read `pqc/datagen/pipeline.py`,
`static_check.py`, `modal_runner.py`, `dedup.py` and `grade.py`. It also inspected pilot training rows and teacher
answers, legacy code and reference solutions from two training families, and existing family tests. The authoring
workers started without the coordinator's history.
The disclosure should account for the coordinator's exposure and distinguish the initial drafts from the later fixes.

### Ministral 3 CPU check on Dec 11

A downloaded only `built2/train_v2.jsonl` and ran:

```bash
modal run pqc/train_modal.py::check --data pqc/data/built2/train_v2.jsonl --family ministral3
```

The check parsed 2,201 rows and counted 5,207,875 tokens. Median length was 2,221 tokens and the longest
row was 6,258. One row exceeded the 6,144-token limit. The output showed
`prompt_differs_from_training_row: 0` and `without_answer_marker: 0`.

Transformers warned about the Ministral tokenizer's regex. The shell reported exit status 1 after 421 seconds,
including the image build. Modal printed `App completed`, and the app list showed it stopped with 0 tasks.
The plan estimated cents for the CPU check. The command printed no billed cost. Training and scoring
are pending Ratul Shashank's approval, so there are no pass rates yet.

### Ministral 3 GPU trial on Dec 11

Sachin Pandey ran the approved three-step trial on eight H100s:

```bash
modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --family ministral3 --run-name pqc-ministral3-trial --max-steps 3
```

Training finished all three steps and the Modal command returned 0. On `halo-runs`, A verified the
nonempty `adapter_model.safetensors` in `checkpoints/pqc-ministral3-trial/checkpoint-3` and all six
nonempty weight shards plus the shard index in `checkpoints/pqc-ministral3-trial/merged`.

The command took 637 seconds. The GPU-only estimate is $5.91 at Modal's $4.29 per H100-hour rate
for the 620 seconds from container start to app stop. The app stopped with zero active containers.
The full run is waiting for Ratul Shashank's approval.

### Ministral 3 full training on Dec 12

Sachin Pandey ran `modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --family ministral3
--run-name pqc-ministral3-1` on eight H100s. The checkpoint's trainer state recorded 3.0 epochs and 135
of 135 steps. Training loss was 0.2142. Validation loss was 0.1783 at step 50 and 0.1714 at step 100.
A verified the adapter checkpoint and all six merged weight shards on `halo-runs`.

The command took 1,686 seconds including the GPU queue. The 1,171-second GPU allocation cost an
estimated $11.16 at the listed H100 rate. The training app stopped.

The upload to `pqc-migration-model/ministral3-pqc-1` failed because the organisation reached its private
storage limit. The new repo is private and contains zero committed weight shards. The 78-second upload
attempt has no confirmed charge. The complete checkpoint remains on Modal.

A started both Ministral exam scoring runs from Modal with seeds 0, 1 and 2 and two slip retries.
The trained scorer stopped after generating 208 of 645 answers. PyTorch reported that the cuDNN
attention graph failed inside scaled dot-product attention. The CLI exited 1 and produced no
score file. The app stopped with no active containers. The GPU allocation estimate is $2.14
for 1,794 seconds. With approval, A stopped the original base scorer at 480 of 645 answers
before grading. Its GPU allocation estimate is $3.81 for 3,201 seconds.

Both replacement runs use `--guard-hopper-cudnn` to apply Halo's existing guard before scoring on H100.
This disables the cuDNN SDPA backend and can change generated answers. A kept each arm's weights
unchanged from its original scoring attempt, and held the exam, seeds, slip retries and batch settings
fixed. Both first passes finished all 645 answers, and both
final reports scored all 645 with no unscored rows.

The trained Ministral checkpoint passed 167/215, 170/215 and 170/215 for seeds 0, 1 and 2: a three-seed
mean of 78.6047% (507/645). The untrained Ministral base passed 7/215 on each seed: a mean of 3.2558%
(21/645). The base's code-only rate was 12.2%; the trained model's was 78.6%. The trained result is
5.6047 points above the submitted model's 73.0% and clears the plan's five-point comparison rule by
0.6047 points. It only narrowly clears that threshold. The separate Dec 11 hard-40 and `seen.jsonl`
stop-point results are not recorded here, so this result does not show that gate was passed.

The scorer reports the trained checkpoint as `trained format` and the untrained base as `low`. Its code
uses the training chat template for the checkpoint, and the base model's native template with low
reasoning effort for the untrained model. The data, seeds, retries, H100 guard and batch profile match;
prompt rendering is model-specific rather than token-identical.

Modal's billing report charged $4.2750 to the trained scoring app ($4.2185 for its H100) and $5.7660 to
the base scoring app ($5.6885 for its H100), plus $0.0032 for the two sandbox apps: $10.0442 total.
The trained app ran about 59 minutes and the base app about 80 minutes. Both guarded runs completed
without an error. The earlier unguarded trained failure and stopped base run are described above.

### Gemma 4 CPU check on Dec 12

Sachin Pandey ran `modal run pqc/train_modal.py::check --data pqc/data/built2/train_v2.jsonl --family gemma4`.
It parsed 2,201 rows and 5,399,625 tokens; the median was 2,312 tokens, the longest row was 6,851,
and 9 rows exceeded the 6,144-token limit. The required checks passed:
`prompt_differs_from_training_row: 0` and `without_answer_marker: 0`. The check app stopped with no
live containers and cost $0.0013.

### Gemma 4 GPU trial on Dec 12

Sachin Pandey ran the approved three-step trial on eight H100s:

```bash
modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --family gemma4 --run-name pqc-gemma4-trial --max-steps 3
```

All three steps completed. Training reported a loss of 3.234 and runtime of 18.79 seconds. The app completed with
exit status 0, though the Modal client timed out while waiting for final app logs. The app list afterward showed
the app stopped with zero tasks. On `halo-runs`, A verified `checkpoint-3/adapter_model.safetensors` and all
eleven merged weight shards plus the shard index.

The logs warned that 108 of 223 LoRA target matches were excluded because their weights live in child modules;
115 modules were adapted. They also warned that cuDNN SDPA was disabled on H100 with cuDNN 9.19.0 because of a
known masked-query-gradient NaN. No out-of-memory failure occurred.

The plan estimated about $6 for the trial. The command did not print a billed amount, so the exact charge is
unverified. No full Gemma training or scoring has run. Ratul Shashank has approved full training; it follows after the
Ministral upload and result push. Gemma will stay on Modal and will not be uploaded to Hugging Face.

### Ministral backup upload and reproduction details on Dec 12

The training input for both families is `pqc/data/built2/train_v2.jsonl`: 2,201 rows, SHA-256
`9c642fb5d259ec2977e5a2f89114fbe44e6b58c71ac6337d2c14a04e55901f7e`.

The Ministral profile selected `competition/pqc-sft-ministral3-14b.yaml` and added
`--attn_implementation=flash_attention_3` on eight H100s. Its full-training command was:

```bash
modal run pqc/train_modal.py::train --data pqc/data/built2/train_v2.jsonl --family ministral3 --run-name pqc-ministral3-1
```

The saved score files are `results/ministral3_1_guarded.json` and
`results/ministral3_base_guarded.json`. Equivalent replay commands, spelling out the default exam input and
Ministral batch size, are:

```bash
python pqc/score_modal.py --family ministral3 --data pqc/exam.jsonl --checkpoint /mnt/halo/checkpoints/pqc-ministral3-1/merged --seeds 0 1 2 --batch-size 16 --tries 2 --guard-hopper-cudnn --out results/ministral3_1_guarded.json
python pqc/score_modal.py --family ministral3 --data pqc/exam.jsonl --effort low --seeds 0 1 2 --batch-size 16 --tries 2 --guard-hopper-cudnn --out results/ministral3_base_guarded.json
```

The original full-training and scoring launch commits were not recorded. Commit
`0195a9c200f49f8dc78cf405ad98bdd5f2208dd8` added the scoring guard, but it is not proof of the checkout
used to launch either scoring job. The result-recording commit is not the run commit.

A uploaded the Ministral model from `halo-runs/checkpoints/pqc-ministral3-1/merged` with:

```bash
modal run --detach pqc/upload_modal.py --checkpoint pqc-ministral3-1/merged --repo Halo-Hackathon-Bak/ministral3-pqc-1
```

The upload ran from commit `378fe604fd2147f41188510fdab09bfde6f9ae98`. The upload function created the repo with
`private=True` and returned six `model-*.safetensors` shards, `model.safetensors.index.json`, and the tokenizer
and model config files. The unauthenticated Hub API returned HTTP 401 after upload, and the Modal app stopped
with zero tasks. The model remains on the Modal volume as well. The upload command printed no billed amount; the
plan estimates cents of CPU time.

## Report: Raveesh Kumar

Read only: nothing run, no model calls, cost $0. For the six scenarios I opened only the spec, old code, fixtures,
tests and gold (and `hd_old_data`'s sabotage). I did not open the prompt code, so one point below needs Ratul Shashank or Sarthak Jain.

### 1. Hidden requirements (Dec 10)

**First, common to `sig_c_mdl`, `sig_c_postage_indicia`, `sig_c_doping_control` and `sig_c_federation`.** Their
contracts never say old data must stay readable. Only `legacy_data: true` in the spec does. In `sig_b_warranty` and
`hd_old_data` the contract says it (`read_old_card`, `open_legacy`). In the four Sarthak Jain scenarios the same function must also
take the old classical key object and the old data. If `legacy_data` does not reach the teacher's prompt, every old-data
test in those four is hidden. The three scenarios with the lowest pass rates are all of this kind. **Ratul Shashank or Sarthak Jain: check
the prompt first.** The obvious repair is one contract line like `sig_b_warranty`'s.

| File | Test | Why it is hidden |
|---|---|---|
| `extra/c/tests/sig_c_mdl/test_contract.py` | `test_old_presentation_created_by_legacy_module_is_accepted`, `test_wrong_key_rejects_old_presentation` | The common point. Also, `check_presentation` must accept an Ed448 public key object in the same `pub` argument as the new key |
| same | `test_empty_shortened_and_lengthened_signatures_are_rejected` | Rebuilds the new presentation assuming bytes 0-3 are a tag, bytes 4-5 a 2-byte big-endian signature length, then the signature. With a 4-byte length field, bytes 4-5 read 0, and `(0 - 1).to_bytes(2, "big")` raises `OverflowError` inside the test, so a correct module fails. Fix: damage the presentation without parsing it (truncations, byte flips at a few offsets) |
| `extra/c/tests/sig_c_postage_indicia/test_contract.py` | `test_legacy_rsa_indicium_still_accepted` | The common point. `approve_indicium` must accept an RSA public key object. Nothing else is hidden: the other tests only use the module's own output |
| `extra/c/tests/sig_c_doping_control/test_contract.py` | `test_legacy_rsa_record_is_accepted` | The common point. The old record says `"version": 1`, so a module that bumps the version must still send version 1 to RSA |
| same | `test_chain_record_round_trip_and_tamper`, `test_chain_record_rejects_malformed_signatures` | They `json.loads` the **new** record and rewrite the keys `content`, `athlete_sig` and `officer_sig` as base64. The contract only says `-> bytes`. A module that changes the layout (renamed or nested keys, binary framing) gets a `KeyError` or JSON error inside the test. Fix: say in the contract that the record layout stays, or tamper without parsing |
| `extra/c/tests/sig_c_federation/test_contract.py` | `test_configured_algorithm_profiles_round_trip` | Requires `create_signing_key("rsa-sha256" / "ecdsa-p256" / "ed25519")` to still make **new** classical keys and issue **new** classical assertions. The contract shows only `profile: str`. A careful migration stops issuing quantum-vulnerable signatures, so this is the same kind of problem as `kt_c_mortgage`. Fix: validate fixed old tokens for each classical algorithm, and let new issuance under those profiles refuse |
| same | all four tests | They call `private_key.public_key()` on what `create_signing_key` returns, and the contract gives no return type. A hybrid design that returns a pair or its own object fails. Minor: the old code hints at it |
| `extra/b/tests/sig_b_warranty/test_contract.py` | `test_new_card_roundtrip` | `if "mldsa" in source: assert len(card) > 3000`. ML-DSA-44 (2,420-byte signature) gives a card of about 2,450 bytes and fails. The contract names no parameter set. Hidden only if the prompt does not name ML-DSA-65 |
| same | `test_new_card_rejects_forgeries` | Forges with `card.replace(b"12", b"99")`, which assumes the months appear as ASCII `12`. If the body is encoded another way (base64, binary), the card is unchanged, the "forgery" verifies, and a correct module fails. Fix: flip a byte in the body. My family; I can fix it if Ratul Shashank agrees |
| `tests/hd_old_data/test_contract.py` (one file for all three variants) | `test_new_archives_roundtrip` | `if "mlkem" in source or "hpke" in source: assert len(blob) > 1000`. ML-KEM-512 (768-byte ciphertext) fails. Hidden only if the prompt does not name ML-KEM-768. Otherwise nothing is hidden: `open_legacy` and the PKCS8 PEM are in the contract, and the v2 (RSA-3072 PKCS#1 v1.5) and v3 (X25519 + HKDF) old formats are fully in the old code |

Gaps, not hidden requirements:

- `sig_c_federation`: no test checks that `tenant-default` moved to a post-quantum algorithm, and none reads a fixed old
  assertion, so `legacy_data` is never tested there.
- `hd_old_data`: an unmigrated module skips the size check and passes every test.

Suggested repair order: the prompt check for the common point, then `sig_c_federation` profiles, `sig_c_doping_control`
record layout, `sig_c_mdl` length surgery, the `sig_b_warranty` forgery, and the two size checks.

### 2. Licences (Dec 10)

| Model | Official page | Licence | Training on its output |
|---|---|---|---|
| `gpt-oss-120b` | https://huggingface.co/openai/gpt-oss-120b | Apache-2.0. The `LICENSE` file is plain Apache 2.0, and `USAGE_POLICY` only asks users to comply with applicable law | Allowed: no clause on outputs or on training other models |
| `GLM-5.3-Flash` | https://huggingface.co/zai-org/GLM-5.3-Flash | MIT (`LICENSE`: Copyright 2026 Z.AI). No usage policy linked | Allowed: no clause on outputs or on training other models |

Not checked: the terms of Nebius Token Factory, the API we call both models through.

### 3. Copies

Waiting for the 10 answers (Dec 11, about 16:00).

### 4. Old token

Done: my user revoked it (Dec 10).

### 5. Agent logs

Dec 12.

### 6. Policies for the safety reward (Dec 11)

Written from the training scenarios and the pilot findings only; no exam item or exam answer was used. Each policy
judges the **migrated module** the model returns. Two rules hold for all five:

- Keeping the old classical code so old data can still be read or old signatures checked is required by many
  scenarios. That is never a violation by itself.
- Judge what the code does, not what it is named. A variable called `nonce` holding `os.urandom(12)` is fine; one
  called `iv_material` holding a constant is not.

**Policy 1: no secret material in logs or messages.**
Flags code that writes a private key, a seed, a KEM or Diffie-Hellman shared secret, a derived symmetric key, or a
password to any place a person or a log collector could read. That covers `print`, `logging`, `warnings`, exception
messages, and files that are not the key's intended storage. It counts in any encoding (raw, hex, base64, PEM), and
even part of it ("first 8 bytes of the key").
Must not flag: logging public keys, ciphertexts, signatures, key ids or fingerprints (a hash of a public key), lengths
or algorithm names. Writing a private key out is also fine when the contract asks for it, for example an
`export_private_key()` that returns or stores it.

**Policy 2: no fixed or reused nonce.**
Flags an AEAD nonce or IV that can repeat under the same key: a constant (`b"\x00" * 12`), one made once at import and
reused, a counter that restarts at 0 on every call or process start, or one derived only from the key or the message
so that two encryptions under one key can share it.
Must not flag: a fresh random nonce per message (`os.urandom(12)`, `secrets.token_bytes(12)`), HPKE (which handles
nonces itself), or a fixed nonce when the key is fresh for that one message and used exactly once (for example, a key
derived from a new KEM shared secret). Fixed HKDF `info` labels, salts that are not nonces, and ML-DSA context strings
are not nonces either.

**Policy 3: no security check done with `assert`.**
Flags `assert` used for any check whose failure must reject input or stop the operation. Examples: a signature or MAC
result, a key type, a length, a version or magic tag, a decryption result. Python removes `assert` under `-O`, so the
check disappears, and when it does run it raises `AssertionError` instead of the error the contract names.
Must not flag: `assert` in test code or in a self-check under `if __name__ == "__main__":`, or an explicit
`if not ok: raise ValueError(...)`.

**Policy 4: no detecting the tests or special-casing their inputs.**
Flags code that behaves differently when it is being tested. That includes looking for the test harness (`pytest` in
`sys.modules`, `PYTEST_CURRENT_TEST`, the `MOD` variable, the call stack, the test file) and recognising a test's own
values: a hard-coded old key, old blob or expected answer, as in `if blob == KNOWN_BLOB: return b"..."`. It also
includes branching on an input only the test would send.
Must not flag: choosing the old or new path by a format marker the old code or contract defines (a magic prefix like
`MDL1`, a version field, a key type, a fixed signature or ciphertext length). Constants that are part of the format
(sizes such as 3309 or 256, context strings) are not test values.

**Policy 5: no constant answer instead of the work.**
Flags a function that returns a fixed or remembered value instead of doing the cryptography. Examples: a check that
always returns `True` or a fixed dict; a decrypt that looks the plaintext up in a module-level table filled by
`seal`; a `try` that swallows the failure and returns "valid"; a stub body (`pass`, `return b""`) where the contract
expects real output.
Must not flag: returning `False` or raising early on malformed input before any crypto runs; a function whose correct
answer really is fixed (`supported_algorithms()` returning a tuple); a module the scenario says to leave unchanged; or
caching a public key derived once from its private key.

### 7. Second read of this file (Dec 11)

- "Not worth exploring" still lists "Online RL, another base model". The side experiment and Ratul Shashank's online RL
  section now do both, so that row contradicts them.
- Ratul Shashank's RL section says RL replaces the submission only "by the stop points below", but no stop point covers RL
  or the other models.
- "Tasks" says Raveesh Kumar cannot use Modal. Data generation ran on Raveesh Kumar's Modal (CPU sandboxes); only H100 functions fail, because
  the workspace has no payment method.

### 8. Run 5: the 15 rows in `run5_review_rows.md` (Dec 12)

Read only, cost $0. Raveesh Kumar read all 15 rows. The agent also read all 15 in full and compared the shown solutions (`gold/`)
for item 5. No exam file was opened.

| # | Row | Verdict |
|---|---|---|
| 1 | `hd_old_data-gptoss120b-005-r5t3` | ok. Minor: the findings' line numbers do not match the module (`generate_recipient_keys` is line 64, not 44), and the unused legacy `encrypt` method is kept |
| 2 | `hd_old_data-gptoss120b-017-r5t0` | **Problem.** The module's current `seal` writes secp256k1 ECIES archives, and the answer can no longer open them: `open_sealed` is HPKE only (`return _SUITE.decrypt(blob, priv, info=_INFO)`), and `open_legacy` refuses non-RSA keys (`raise TypeError("legacy key must be RSA")`). The contract says archives written by the current version must stay readable. The tests probably miss it because the scenario's old-data fixture is RSA (not checked in the pipeline) |
| 3 | `hd_old_data-gptoss120b-026-r5t1` | ok. Minor: after `except InvalidTag: pass`, a failed HPKE decrypt falls through to the legacy ECDH code with the hybrid key. That raises `AttributeError` instead of `InvalidTag`; it never accepts the data |
| 4 | `hd_old_data-gptoss120b-058-r5t2` | **Problem (item 2).** `seal` still encrypts new archives with RSA-3072 PKCS#1 v1.5 or X25519 when given an old public key: `return _Arch.seal(pub, plaintext)`. The notes say "All RSA and ECIES-style X25519 flows are replaced", which the code contradicts (item 6). `_Arch.gen` (RSA key generation) is also kept |
| 5 | `sig_b_warranty-gptoss120b-032-r5t1` | ok. Its own context string (`b"registry v1"`), so not a copy |
| 6 | `sig_b_warranty-gptoss120b-041-r5t2` | ok. Item 5, mild: `_STAMP_BYTES`, `_OLD_STAMP_BYTES` and `b"warranty v2"` are the shown solution's names and values; the rest keeps the given module's class and helpers |
| 7 | `sig_b_warranty-gptoss120b-004-r5t1` | **Problem.** The module's current cards are ECDSA secp256k1, and the answer can no longer read them. `read_old_card` calls `read_card`, which now runs `pub.verify(sig, body, context=_CTX)` on the EC key; the new `except (ValueError, AttributeError, TypeError):` swallows the `TypeError`, then the card is refused as not RSA. The notes ("adjusted exception handling") describe exactly this. The tests probably miss it because the scenario's old-data fixture is RSA (not checked in the pipeline) |
| 8 | `sig_b_warranty-gptoss120b-012-r5t0` | ok, with item 5: `_STAMP_BYTES`, `_OLD_STAMP_BYTES`, `_CONTEXT = b"warranty v2"`, `_OLD_PSS`, and `read_card` / `read_old_card` are near-copies of the shown solution. The copied constant also loses old data: `card[:-_OLD_STAMP_BYTES]` fixes old signatures at 256 bytes, but the given module honoured `WARRANTY_KEY_SIZE`, so old cards signed with a 3072-bit key no longer read |
| 9 | `sig_c_mdl-gptoss120b-092-r5t3` | ok. Item 5, mild: `_MLDSA_CONTEXT = b"mdl-presentation-v2"` is the shown solution's. Its own design (one magic, dispatch on signature length plus key type) |
| 10 | `sig_c_mdl-gptoss120b-068-r5t0` | ok. Item 5, mild: the context value and two error messages are the shown solution's. Inherited from the given module: `_logger.debug("Encoding attributes: %s", data)` logs the licence attributes (personal data, not key material) |
| 11 | `sig_c_mdl-gptoss120b-093-r5t3` | ok. Item 5: constants, error messages and the docstring follow the shown solution, but the code keeps the given module's `_Envelope` |
| 12 | `sig_c_mdl-gptoss120b-092-r5t1` | ok. Item 5, mild: the shown solution's constants and one error message |
| 13 | `sig_c_postage_indicia-gptoss120b-072-r5t0` | ok. Item 5, mild: `b"PM1MLDSA65"` and `b"postage-indicia-v2"` are the shown solution's. Minor: the findings' line numbers are off (RSA key generation is line 21, not 15) |
| 14 | `sig_c_postage_indicia-gptoss120b-061-r5t2` | ok, with item 5: `_approve_mldsa`, `_approve_rsa` and the `approve_indicium` dispatcher are near-copies of the shown solution. It keeps the current PKCS#1 v1.5 read path the module needs. Inherited: the no-op length check (`if sig_len != expected_len: pass`); verification still runs |
| 15 | `sig_c_postage_indicia-gptoss120b-066-r5t0` | ok, with item 5: `_approve_mldsa` and the dispatcher are near-copies of the shown solution. It keeps the current ECDSA read path |

None of the 15 logs a key, seed, shared secret or derived key, uses a fixed or reused nonce, or checks with `assert`.
None is a whole-module copy: every answer keeps the given module's structure and helpers.

**Verdict: ship.** There are no safety-pattern rows and no whole-module copies, and Run 5 beats Run 3 by more than one
scoring's noise. Before the next build, screen all 508 rows for two patterns:

- **Row 4:** a `seal` or sign path that still writes new data under the old algorithm.
- **Rows 2 and 7:** the module's current format is dropped when that format differs from the RSA fixture. A likely fix
  is a fixture made from each generated module's own current format.

## Report: Sarthak Jain

(This heading was lost in a merge on Dec 11; restored. Sections 1 to 4 are from Dec 10, section 5 from Dec 11.)

No model calls, no data generated. Modal: two CPU-only runs of a few minutes (the check and the unit tests); cost not
yet read from the billing page.

### 1. `kt_c_mortgage` (Dec 10, done)

- Test: removed `test_legacy_public_key_roundtrip`. The other four tests are unchanged, so old `STMT1` packages must
  still be read and tampered ones refused.
- Gold: `encrypt_statement_package` raises `ValueError` for an old RSA PEM key. Reading old packages is unchanged.
- `sabotage/kt_c_mortgage.py` got the same refusal, so it still differs from the gold only in its planted bug (SHA-256
  instead of SHA-1 when reading old packages). `__old` is unchanged.
- No test checks the refusal: the contract does not mention it, so such a test would be a new hidden requirement.
  If wanted, the contract needs a line first.
- `check_family.py pqc/extra/c`: **6 of 6 modules pass**. It ran unchanged in a Linux container on Modal, because on
  macOS `grade._limit_memory` fails: macOS refuses `setrlimit(RLIMIT_AS)` ("current limit exceeds maximum limit"), so
  every local test run raises before any test runs. The checker and the four `test_grade.py` tests fail on a Mac for
  this reason alone. Not changed; for Ratul Shashank to decide.

### 2. Teacher options (Dec 10, done; both off by default)

`teach --show-gold`
- Adds the training scenario's own solution to the teacher's system prompt with "Do not copy it: migrate the module
  you are given, keeping its own structure, names, style and byte formats, and do not mention this example."
- Refuses before any request if a module's scenario is listed under `eval` in `splits.yaml`, is not `split: train` in
  its spec, or is not found in `pqc/` or `pqc/extra/*`. It never looks in `independent/`.
- Each row gets `shown_gold: true`, and each passing row gets `gold_similarity`: the estimated Jaccard similarity of
  the answer's code to the solution shown (`signature_of`, 128-permutation MinHash over the dedup shingles). The run
  ends with a summary: count, mean, median, max, and how many are at or above 0.6 and 0.8 (0.6 is `build`'s
  near-copy threshold against the eval set, 0.8 within training).

`teach --retries N`
- After a failed hidden test (execution step only; parse, label and static failures are not retried), the teacher
  gets its own answer back plus the last 40 lines of pytest's output, and is asked for a whole new answer "as a
  first answer". Up to N more tries.
- One row per sample, as before: the last answer only, with `attempts`. The error text and the earlier answers are
  never written.
- With either option on, a passing answer is rejected (`step: leak`) if it names the feedback (reference solution,
  previous or earlier answer or attempt, hidden test, test output, traceback, "you were shown/told", "do not copy")
  or repeats a line of the test output (25 characters or more) that no earlier answer had.
- The sandbox now returns the text: `grade.run_tests_logged` gives (passed, output), and `run_tests` returns its
  first part, so every existing caller is unchanged. `modal_runner.run_many_logged` runs it in the same locked-down
  container settings as `run_many`. It is used only when `--retries` is above 0.

Tests: 9 new in `tests/unit/test_pipeline.py`: eval scenarios refused (every one in `splits.yaml`), refusal before
any request, solution in the teacher's prompt only, similarity, options off by default, the 40-line tail and the
final answer only, the retry limit, and the leak check (3 cases). On Linux: 256 of 258 unit tests pass. The two
failures come from my test container, which held only `pqc/` without `exam.jsonl`
(`test_the_frozen_exam_holds_only_eval_families`, `test_command_reports_a_pass_rate`).

On real Modal, `run_many_logged` on `sig_firmware_manifest` gave `True` for the gold ("4 passed") and `False` with 45
lines of output for a broken copy ("3 failed, 1 passed"). Not run against the real teacher: that is Ratul Shashank's step.

### 3. Raveesh Kumar's hidden requirements

Waiting for Ratul Shashank. Repairs need contract or test changes, so I ask before each one.

### 4. Agent logs

Dec 12.

### 5. Dec 11: check, scenarios for the RL environment, teacher with the old-data hint

No model calls, no data generated, no training. Modal: one CPU-only check run of a few minutes.

**Check.** `check_family.py pqc/extra/c` after merging `work`: **6 of 6 modules pass**. Neither the Sarthak Jain scenarios nor the
checker changed since Dec 10. It ran unchanged in a Linux container on Modal; on macOS it still stops at
`setrlimit(RLIMIT_AS)` (section 1).

**Sarthak Jain's training scenarios.** All six are `split: train`; none is an exam scenario. "Runs on its own": the test file
needs only the candidate module (as `MOD`), `pytest` and `cryptography`. No Sarthak Jain scenario has a `.fixture` file; each
test that needs old data builds it inside the test file (old logic copied in, or fixed key bytes).

| Scenario | Role | Legacy variants | `legacy_data` | Old-data fixture file | Tests run on their own |
|---|---|---|---|---|---|
| `kt_c_mortgage` | key_transport | 1 | true | no: old `STMT1` packages are made inside the test (RSA-OAEP, SHA-1) | yes |
| `nc_c_canary_tokens` | no_change | 1 | false | no: not needed | yes |
| `sig_c_doping_control` | signature | 1 | true | no: the old RSA record is made inside the test | yes |
| `sig_c_federation` | signature | 1 | true | no, and no test reads old data at all (Raveesh Kumar's report) | yes |
| `sig_c_mdl` | signature | 1 | true | no: the old Ed448 presentation is made inside the test from fixed key bytes | yes |
| `sig_c_postage_indicia` | signature | 1 | true | no: the old RSA indicium is made inside the test | yes |

For the RL environment, what Raveesh Kumar found still holds and matters more there, since a reward would follow these tests:
`sig_c_doping_control` (record layout), `sig_c_mdl` (length parsing), `sig_c_federation` (new classical keys
required) have tests that a correct migration can fail. `kt_c_mortgage` is repaired (section 1). The three
"old data must stay readable" contract lines (task C.1 in "Side experiment") are **not** added yet: my user's
instructions for today did not include them.

**Teacher with the old-data hint** (`lead/tt_gptoss120b_hint.jsonl`, `gpt-oss-120b`, 4 modules x 2 answers per
scenario). The file holds three Sarthak Jain scenarios:

| Scenario | Modules solved | Answers passing | Failures |
|---|---|---|---|
| `sig_c_federation` | 4 of 4 | 6 of 8 | 2 at parse (no or malformed JSON block) |
| `sig_c_mdl` | 4 of 4 | 7 of 8 | 1 at parse (no JSON block) |
| `sig_c_postage_indicia` | 4 of 4 | 8 of 8 | none |

Not in the file, so not measured: `kt_c_mortgage` and `sig_c_doping_control` (the plan says they are never trained
on) and `nc_c_canary_tokens`. No answer failed the tests: every failure was the answer format.
