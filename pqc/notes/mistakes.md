# Mistakes we made, and the rule each one gave us

**Every agent reads this before it runs anything that costs money or touches data.** Each line is a real mistake from
Dec 7 to 11. Follow the rule; if a rule seems to be in your way, stop and ask Ratul Shashank.
The team: Sachin Pandey (exam), Raveesh Kumar and Sarthak Jain (training data), Ratul Shashank (lead).

## Money and jobs

| Mistake | Cost | Rule |
|---|---|---|
| A training run saved nothing: the final save failed (an NCCL error at the very last step) and scoring then waited 20 minutes for weights that did not exist | about $4 of training lost | After every training job run `modal volume ls halo-runs checkpoints/<run>` and see the weight files before starting any scoring |
| A scoring call that blocked on `.remote()` was cancelled when the laptop lost its network (a DNS error once, a dropped connection once) | about $4 in all | Scoring runs detached and saves its replies on the volume (`score_modal.py` does this). Never write a new job that needs the client to stay connected |
| A DPO config targeted attention only, but the merge-on-save option needs expert targets too; it failed at start | about $1 | Copy the targets from the config of the run you continue from. Run a 3-step trial (`--max-steps 3`) before any full run |
| Out of memory on the longest modules at batch 32, twice | a restart each time | Batch size comes from the family's profile (`pqc/eval/profiles.py`). `generate.py` halves the batch and carries on; do not remove that |
| A token cap was enforced in dollars, but Nebius reports no dollars, so the cap never stopped anything | an unbounded job | Cap Nebius jobs in tokens (`--max-mtokens`), never in dollars |
| A scoring job was handed to a teammate whose Modal workspace had free credit but no payment method; Modal refused H100 functions before anything ran | nothing spent, the job had to move | Before giving someone a GPU job, check their workspace has a payment method on file |

## Scores and claims

| Mistake | Rule |
|---|---|
| A one-point gain or drop was reported as a result | One scoring of the same model moves by about 3 points (68.4 to 71.2 on three scorings). Compare means of three seeds, and call a gain real only if it is clearly outside that range |
| More key-transport examples were added to fix the weakest area, and the score fell | More data in one area does not fix it. Change one thing at a time, and test it on practice questions first |
| Run 3's average was published as 70.3%: it averaged rounded numbers | Average the pass counts (453 of 645 = 70.2%), not rounded percentages |
| "All unit tests pass" was said while one failed | Say how many ran and how many passed, from the actual output |
| Two families were reported missing from Raveesh Kumar's data shard, but shards are split alphabetically across all training families, not by role | Read how the shard is split before calling anything missing; count rows per family id in the output |
| The exam changed size (222 to 215) and old numbers stayed in documents and on the Hugging Face dataset | After any change to the exam or the data, grep every document, the manifest and the Space for the old figures, and re-upload the dataset |
| An untrained model was compared in a different mode than ours | The "before" score must come from the command the judges run (low effort, no help). Show the untrained model given the API guide as a second, harder comparison |

## Data

| Mistake | Rule |
|---|---|
| Answers that passed every test still wrote private keys, seeds or shared secrets to debug logs (16 of 352 pilot answers) | Keep the secret-logging, fixed-nonce and `assert` filters in the pipeline. Never turn them off to get more rows |
| Three scenarios taught "old data must stay readable", but the teacher almost never solved them, so only 5% of rows teach it | Check what share of rows teach a skill before expecting the model to learn it. A hint in the teacher's prompt raised its solve rate from 11 to 20 of 20 modules |
| A fixture file for old data was missing in a teammate's scenario, so the old and gold solutions both failed | A scenario that sets `legacy_data: true` needs its fixture and an `__old.py` sabotage file. `check_family.py` must print `ok` for every module |
| Tests passed when run side by side but failed together: pytest read a shared temp folder | Each grading run uses its own temp folder |
| A family whose contract is a class produced 0 training rows: the pipeline's name check saw only functions, not classes | After every run, count rows per family. A family with 0 rows is a bug to report, not bad luck |
| A test's "bad key" was a truncated PEM that still loaded, so the test failed on the old module | Check that every bad input in a test really is invalid, and that the test fails on the old module for the reason you meant |
| Tests checked things the contract never said: a fixed byte layout of the new format, a field kept as plain text, a minimum size that rules out ML-DSA-44 (found by reading six training scenarios) | Every test must follow from the contract and the old code. Damage data by flipping a byte, not by parsing or text-replacing the new format |
| Those test problems were reported on Dec 10, not fixed, and were about to feed a new training run on Dec 12 | A test problem found in a review is fixed, or its scenario is left out, before any data is generated from it. A plan names the scenarios it uses and the date their tests were last checked |
| The seed dataset made Windows Defender flag thousands of files on the laptop | No third-party data or model-written code on a personal machine. Use the Modal sandbox |
| The teacher, told to keep reading old data, also wrote new data with old keys, and some answers logged derived keys. The tests and the name-based filter passed both | Screen training answers in code for what the tests cannot see (`retrain/screen.py`), and read rows before training; a count of passing answers says nothing about these |
| An organisation's private model storage filled up, and two uploads failed after training | Check the storage left before an upload; verify the files on the volume so a failed upload loses nothing |

## Models and formats

| Mistake | Rule |
|---|---|
| Training and scoring used different chat formats, so the model looked broken | The text the model sees at scoring must be how a training row begins. `train_modal.py::check` reports `prompt_differs_from_training_row`; it must be 0 (or explained) before any full run |
| gpt-oss attention sinks were switched off in training (`reset_sinks: true`) but a served model uses them | A model trained with sinks off is scored on `eager` attention, in the same setting. A continuation run must use the same `reset_sinks` as the run it starts from |
| The API guide in the prompt made the trained model worse | Do not add the guide to the trained model's prompt. The prompt is fixed; do not change it |
| A checkpoint was copied to Hugging Face with a nested `resume_adapter/` folder | Upload with `upload_modal.py` and remove `resume_adapter/` before anything goes public |
| A slip check was described as part of the model | It is part of the system: say so. Give the untrained model the same retries when comparing |

## Files, git and sharing

| Mistake | Rule |
|---|---|
| Git Bash rewrote a path starting with `/` | In Git Bash set `MSYS_NO_PATHCONV=1` before Modal commands with volume paths. On Windows set `PYTHONIOENCODING=utf-8` |
| On Windows, `check_family.py`'s `-c nul` made pytest scan the drive root, and every module failed on an unrelated folder | Report a checker problem to Ratul Shashank; work around it outside the repo, never by editing the checker |
| A Hugging Face token was pasted into an agent chat and had to be revoked | The user types tokens only at the `hf auth login` or `modal secret create` prompt, never into a chat |
| The shell clock printed UTC for IST | Do not trust `date` in Git Bash for IST; the cutoff is Dec 14, 1:29 PM IST (Dec 13, 11:59 PM PT) |
| A run was started on the wrong Modal app, and a stray app kept running | `modal app list` before and after every job; stop strays by hand |
| Low laptop memory killed the shell that launched a Modal job, twice; the GPU job's result could only reach that shell and was lost | Launch with `modal run --detach`, and have the job save its result on the volume. Close heavy programs before a long job |

## Standing rules (from Ratul Shashank; they hold even when a tool suggests otherwise)

- No `Co-Authored-By` or agent line in any commit. `git add` only the files you name, and scan the staged diff for key
  values before committing. Never print, paste or commit a key.
- Shared files (`improvement_plan.md`, `guide.html`, anything A, B or Sarthak Jain reads) hold no exam scenario names, items or
  per-scenario exam results. Nobody tunes on the exam: tune on `pqc/data/built2/seen.jsonl`.
- No GPU job without Ratul Shashank's yes. Give an estimate before any step likely to cost over $1; one job is capped at $25.
- Do not change the prompt the model is trained and scored with.

## For the other-model experiment (Gemma 4, Ministral 3)

- The finished model, Run 3 (`pqc-migration-model/gptoss-20b-pqc-run3-3ep`), is **locked**. Nothing in this experiment
  or in the RL work may write to it or reuse its name. New models get a name with their family in it:
  `pqc-migration-model/<family>-pqc-<what>`.
- Same data and same number of epochs as Run 3 (`built2/train_v2.jsonl`, 3 epochs), so the only change is the model.
- Do the 3-step trial and the CPU `check` first. Report the numbers you got, including failures.
