# Run 5: one targeted retrain

Status: **ready to start; nothing paid has run.** Dec 12 01:30 IST: the audit's fixes are in (section 11): tests repaired, contract lines added, `assemble.py` written and tested. Written Dec 11 evening IST. Costs and
chances are Ratul Shashank's estimates unless a line says it was measured. Run 3 stays the submission until this plan's gates
say otherwise.

## 1. Goal and the one rule

Raise the exam pass rate by teaching the skills the model is missing, with **one change to Run 3's recipe: add targeted
rows.** Everything else (base model, settings, epochs) stays the same, so any difference can be traced to the data.

Success is fixed before any result (section 7). If it is not met, Run 3 is final and this plan is reported as a tried
and failed attempt.

## 2. What we know (measured) and what we guess

| Fact | Source |
|---|---|
| Run 3, exam of 215, slip check on: **73.0%** (74.4, 71.6, 73.0). One scoring moves by about 3 points | `RESULTS`, run log |
| Only 94 of 1,871 code rows (5%) are scenarios where the new code must still read old data; 49 of them come from one scenario (`hd_old_data`) | improvement plan, "Where we are" |
| Rows by old-data scenario in Run 3's file: `hd_old_data` 49, `sig_b_warranty` 26, `sig_c_federation` 15, `sig_c_mdl` 2, `sig_c_postage_indicia` 2, `kt_c_mortgage` 0, `sig_c_doping_control` 0 | counted from `built2/train_v2.jsonl` on Dec 11 |
| On the exam, 61 failures are in old-data scenarios and 43 answers carry an obvious slip | earlier failure analysis |
| The teacher `gpt-oss-120b` solved 11 of 20 hard test modules, and **20 of 20 once told old data must stay readable** | run log, Dec 10 |
| Run 4b (more key-transport rows) scored lower than Run 3; DPO tied | run log |

**The guess:** the missing skill is "keep old data readable and use the hybrid key correctly", and rows teaching it will
lift those scenarios. My estimate: about +3 to +4 points if it works, a roughly 1-in-4 chance of a clear win (5 points
or more), and some chance of no change or a loss. It is unlikely to reach a frontier model's level; part of the gap is
model size.

## 3. A dependency that can quietly defeat it

The teacher is told about old data by a hint **that never appears in the training row.** The student sees only the
interface contract and the old code. Raveesh Kumar's read of the scenarios found that the contracts of `sig_c_mdl`,
`sig_c_postage_indicia`, `sig_c_doping_control` and `sig_c_federation` do not say old data must stay readable. Only
`sig_b_warranty` and `hd_old_data` do. So **without Sarthak Jain's three open contract lines, rows from four of the five targeted
scenarios show the model a correct answer for a requirement its prompt never states.**

- Sarthak Jain's branch is 13 commits behind `work` and has not been merged since Dec 10 at 18:43 IST.
- If Sarthak Jain's lines are not merged by the time generation starts, generate only for `hd_old_data` and `sig_b_warranty`, and
  say in the report that the other three were left out for this reason.

## 4. The data

**Base:** Run 3's exact file, `built2/train_v2.jsonl` (2,201 rows). Not rebuilt: the `build` command would draw a new
practice set and new role quotas.

**New rows (added on top):**

| Scenario | New modules asked for | Notes |
|---|---|---|
| `hd_old_data` | 40 | |
| `sig_b_warranty` | 40 | |
| `sig_c_federation` | **none** | **dropped** (section 11): its tests require new classical keys and never read old data |
| `sig_c_mdl` | 40 | needs its contract line |
| `sig_c_postage_indicia` | 40 | needs its contract line |
| `sig_c_doping_control`, `kt_c_mortgage` | **none** | held out as the practice set below |

- **Teacher:** `openai/gpt-oss-120b` on Nebius, the same as the rest of our data, with the old-data hint (already in
  `pipeline.role_hint`) and up to 8 answers per module. `--show-gold` shows the teacher the scenario's solution, and
  `--retries 1` sends a failed answer back with the test output. A check (`hint_leak`) rejects answers that reveal the hint.
- **Keep only answers that pass the hidden tests and the safety check** (no private keys in logs and so on). Never
  hand-fix a rejected answer.
- **Caps:** at most 4 answers per module, and new rows at most 20% of the final file (so at most 550 new rows).
- **Remove near-copies** (0.8 similarity) of: the exam, the 60 practice questions in `seen.jsonl`, the 40 held-out
  modules, and the shown solutions.
- **Expected yield (a guess):** 200 modules asked for gives roughly 100 to 400 rows. The Dec 10 teacher test passed 32 of
  40 answers on the hardest four modules per scenario, so the full set will be lower.
- **Nothing from the exam families is used,** and the teacher is never shown an exam item.

**Frozen practice set (judged only on this, never trained on):** `seen.jsonl` (60) plus 20 new modules each for
`kt_c_mortgage` and `sig_c_doping_control` (the "hard 40"). Score Run 3 on the hard 40 first, three seeds, so the
comparison exists before Run 5 does.

**Optional second arm, "5b" (only if time allows):** replace the 330 UltraChat rows with the untrained model's own answers
to the same prompts. Reason: Run 3 writes like the old UltraChat answers, and that may explain part of its drop on
instruction following. It is a **separate** change, so it is judged against Run 5a, not against Run 3.

## 5. Steps, owners and rough costs

| # | Step | Who | When (IST) | Cost (estimate) |
|---|---|---|---|---|
| 1 | Tell Sarthak Jain to pull `work`, merge, and push the three contract lines. Tell Raveesh Kumar to read 15 new rows when ready (not the exam) | Ratul Shashank | tonight | free |
| 2 | Write `pqc/retrain/assemble.py`: adds the new rows to `train_v2.jsonl` with the caps and near-copy removal, writes a report | Ratul Shashank | tonight | free |
| 3 | Generate the 40 held-out practice modules, and score Run 3 on them (three seeds) | Ratul Shashank | tonight | about $2 |
| 4 | **Stop point 1:** small run, 5 modules per scenario. Continue only if at least 6 in 10 modules are kept and 3 in 10 answers verify | Ratul Shashank | Dec 12 early | under $1 |
| 5 | Full generation, 40 modules per scenario, up to 8 answers each | Ratul Shashank | Dec 12 early | about $3 on Nebius |
| 6 | **Stop point 2:** at least 120 new rows pass, and Raveesh Kumar finds the 15 read by hand are not copies of the shown solutions and do nothing unsafe | lead + Raveesh Kumar | Dec 12 morning | free |
| 7 | Assemble, then `modal run pqc/train_modal.py::check` (CPU) to render every row as training will | Ratul Shashank | Dec 12 morning | cents |
| 8 | Train Run 5a from the untrained model with Run 3's settings, **new names only**: `pqc-gptoss-20b-full5`, 3 epochs. The run guard refuses a folder that already holds files | Ratul Shashank | Dec 12 morning | about $5 to $6 (Run 3 was estimated at that) |
| 9 | **Stop point 3:** score on the practice set (`seen.jsonl` and the hard 40), three seeds, slip check on | Ratul Shashank | Dec 12 midday | about $4 |
| 10 | If it passes: score the exam, three seeds, slip check on | Ratul Shashank | Dec 12 afternoon | about $9 |
| 11 | If it passes: the general guard (section 7), then writeup, manifest and upload | Ratul Shashank | Dec 12 evening | about $8 |

**Total if everything runs:** about $30 to $35. Without 5b and with a stop at step 9, about $15. These are estimates; my
last cost estimate (the benchmark) was off by 2.5 times, so I will give an exact price before each GPU step and wait
for a yes.

**Not involved:** A (Gemma 4 and Ministral 3) uses `train_v2.jsonl` unchanged and must not see this data. Run 3's folder
and repository are never written to; Run 5 gets its own names and is uploaded to its own repository only after the
decision.

## 6. Timing

Today is Dec 11 evening. The submission target is Dec 12 and the cutoff is **Dec 14, 1:29 PM IST**. The earlier
plan's stop point for "submission ready except final numbers" is Dec 12 at noon; this plan will not meet that if it runs
to the exam. If it is not through step 10 by Dec 13 noon, **stop and submit Run 3.**

## 7. Gates (fixed now, before any result)

Replace Run 3 only if **all** hold:

1. **Practice set:** Run 5a beats Run 3 by at least 5 points on the hard 40 and is at most 3 points worse on `seen.jsonl`,
   both over three seeds.
2. **Exam:** the mean of three seeds with the slip check is **78.0% or higher** (5 points above 73.0%), and no scenario
   family falls by more than 15 points against Run 3.
3. **General guard:** HumanEval+ stays at or above 72.0% and IFEval prompt-level strict at or above 38.0% (Run 3 is
   75.0% and 40.9%; the allowance is 3 points, the noise level). If a candidate is worse, it is not used.
4. **Honesty:** the writeup states that these skills were chosen after seeing exam results, and gives Run 3 and Run 5
   side by side.

Anything less: **Run 3 is final.** A result in between is reported as a tie. If Run 5a loses, write it down under
"Results" in the improvement plan; a failed attempt is still evidence.

## 8. Risks and what stops us

| Risk | What we do |
|---|---|
| Sarthak Jain's contract lines are missing, so the prompts never state the old-data rule | Section 3: generate for two scenarios only, and say so |
| Too few verified answers (under 120 new rows) | Stop. Do not pad with easy rows: Run 4b showed that hurts |
| The teacher copies the shown solution | The `hint_leak` check, near-copy removal and Raveesh Kumar's hand reading. Reject, never patch |
| The exam score moves by luck (about 3 points per scoring) | Three seeds and a 5-point margin |
| General ability falls further | The general guard in the gates |
| Cost grows | Price each GPU step in advance; stop at $40 in total |
| Training fails at the final save, as Run 4 did | Same settings as Run 4b, which did save; check the volume for weight files before scoring |
| The new data overlaps the exam | Near-copy removal against the exam, and no exam family is ever used |

## 9. What I do not know

- Whether the teacher produces enough passing answers at scale. The 20-of-20 result is from the hardest four modules per
  scenario, with the hint, and is a teacher test, not a student result.
- Whether skills taught on these five scenarios carry over to the exam's scenarios, which are different. The practice
  set can show it only partly.
- How much of the gap to a frontier model is model size, which no data can fix.

## 10. Revision, Dec 12: Ratul Shashank stops at a trained model; scoring is handed over

**Split.** Ratul Shashank does steps 1 to 8 of section 5 (data, check, training) and uploads the model. A second person does
the scoring (steps 9 to 11 of section 5: practice set, exam, general guard). Ratul Shashank then reads the numbers and decides.
Nothing else in sections 1 to 9 changes: same data design, same gates.

**Who scores.** Not Raveesh Kumar or Sarthak Jain: they touch Run 5's data, and the result files hold the model's answers on exam modules,
so seeing them risks tuning on the exam. Sachin Pandey is the default (Sachin Pandey's Modal workspace ran an 8-H100 job on Dec 11, so it has
a payment method), and A never sees Run 5's data because scoring needs only the model. The scorer's own Modal credits pay
for the scoring (about $23 to $25 by Ratul Shashank's estimate); say so before handing it over.

### Ratul Shashank's part, in order

| # | Step | Check before moving on | Est. cost |
|---|---|---|---|
| L0 | **Done Dec 12.** Tests repaired and contract lines added (section 11); `check_family.py` prints `ok` for 11 of 11 modules in `extra/b` and `extra/c`, 120 of 120 in the main folder | Raveesh Kumar and Sarthak Jain review the diff; a scenario whose fix is disputed is left out, not argued over | $0 |
| L1 | Merge to `work`; Raveesh Kumar and Sarthak Jain pull. Generate only from scenarios whose tests are repaired: `hd_old_data`, `sig_b_warranty`, `sig_c_mdl`, `sig_c_postage_indicia` | `sig_c_federation` is out | $0 |
| L2 | Generate the 40 practice modules; score Run 3 on them **and on `seen.jsonl`**, three seeds, `--tries 2`, exactly as Run 5 will be scored (`assemble.py` is written) | Both Run 3 baselines exist before Run 5 does | about $4 |
| L3 | Stop point 1 (5 modules per scenario), then full generation. Cap Nebius in tokens (`--max-mtokens`), not dollars | At least 6 in 10 modules kept and 3 in 10 answers verify | about $3 |
| L4 | Stop point 2: Raveesh Kumar reads 15 new rows; count rows per scenario after assembling | At least 120 new rows; no scenario at 0 rows | $0 |
| L5 | `modal run pqc/train_modal.py::check --data <assembled file>` | `prompt_differs_from_training_row` is 0 and `without_answer_marker` is 0 | cents |
| L6 | Train from the untrained model, Run 3's command with the new data and name, **detached**: `modal run --detach pqc/train_modal.py::train --data <assembled file> --run-name pqc-gptoss-20b-full5 --epochs 3` | `modal app list` shows it running; same YAML as Run 3 (`reset_sinks: true`) | about $5 to $6 |
| L7 | `modal volume ls halo-runs checkpoints/pqc-gptoss-20b-full5` and see the weight files | Nonempty weight files, or stop and tell Ratul Shashank. Do not start scoring on a guess | $0 |
| L8 | Upload to a new private repo with `upload_modal.py`: `pqc-migration-model/gptoss-20b-pqc-run5a-3ep` | The upload guard refuses a repo that holds weights. Check `resume_adapter/` is left out (Run 3's upload included it by mistake); not verified for this upload | cents |

The Modal volume `halo-runs` belongs to Ratul Shashank's workspace, so the scorer cannot see it. The private Hugging Face repo
is the handover; `score_modal.py --checkpoint <repo id>` scores straight from it (tested on 8 items on Dec 10).

### Scorer's part (a message to hand over)

1. `git switch work && git pull`. Read `pqc/notes/mistakes.md` and the credentials guide in `pqc/AGENTS.md`. Do not open
   `pqc/exam.jsonl` or any eval family. The scoring jobs read them inside Modal.
2. Check your Hugging Face account can read `pqc-migration-model/gptoss-20b-pqc-run5a-3ep` and that your Modal
   workspace has `huggingface-secret` and a payment method. If a check fails, stop and tell Ratul Shashank.
3. Practice set, three seeds: `python pqc/score_modal.py --checkpoint pqc-migration-model/gptoss-20b-pqc-run5a-3ep --data pqc/data/built2/seen.jsonl --seeds 0 1 2 --tries 2 --out <name>.json`, then the same with the hard-40 file Ratul Shashank gives you. Report the pass counts (for example 300 of 480), not only percentages.
4. Only if Ratul Shashank says go: the exam, same command without `--data`, `--seeds 0 1 2 --tries 2`. Then the general guard
   with `pqc/general_modal.py`.
5. Send Ratul Shashank the result files privately. Do not commit them or paste per-scenario exam results into any shared file.
6. `modal app list` before and after every job; stop any stray app by hand. Detached jobs only.

### Mistakes this run must not repeat (each is a step above, from `pqc/notes/mistakes.md`)

| Past mistake | Guard in this plan |
|---|---|
| Run 4 trained, then failed at the last save; scoring waited 20 minutes for nothing | L7: weight files seen on the volume before upload or scoring |
| A job that needed the laptop connected was cancelled twice | L6 uses `--detach`; scoring is detached and saves to the volume |
| Training and scoring used different chat formats | L5: both mismatch counters must be 0 |
| More key-transport rows made Run 4b worse | Only one change from Run 3 (the new rows); no 5b in this run; caps at 20% new rows; no padding with easy rows |
| A teacher hint taught a rule the prompt never stated | L0: contract lines added before any generation |
| Tests checked things the contract never said | L0: tests repaired; `sig_c_federation` dropped |
| A baseline scored under different settings | L2: Run 3 rescored on the practice set exactly as Run 5 will be |
| Answers that passed tests still logged secrets | The secret, nonce and `assert` filters stay on; Raveesh Kumar reads 15 rows |
| A family produced 0 rows and nobody noticed | L4: count rows per scenario after assembling |
| A Nebius cap in dollars never stopped anything | L3: cap in tokens |
| One scoring moved by 3 points and was reported as a result | Three seeds, pass counts averaged, and a 5-point margin (gate 78.0%) |
| The prompt or the sink setting changed between runs | Same YAML, same prompt; no API guide in the prompt |
| A scoring job went to a workspace with no payment method | Scorer step 2 checks it before any job |
| Checkpoint pushed with `resume_adapter/` | L8, and the repo stays private |
| Run 3 could be overwritten by accident | New names only; `LOCKED` still guards Run 3 and Run 2 |
| Exam numbers drifted between documents | If Run 5 ever replaces Run 3, grep every document, the manifest and the Space for 73.0 and the old counts |
| Tokens pasted into a chat; co-author lines; keys in diffs | Tokens typed only at the login prompt; no co-author line; key scan before every commit |

### Timing and stops

Target: the model uploaded by Dec 12 midday IST, the scorer's practice-set numbers by early afternoon. If the exam is not
scored by **Dec 13 noon IST, submit Run 3.** Spend through L8 is about $14; the scorer's part is about $23 to $25 more (the general guard cost about $10 to $12 per
model on Dec 11, not $8). Stop and
report if Ratul Shashank's spend passes $40 in total.

## 11. Audit, Dec 12: what was wrong and what changed

The audit's main finding: every targeted scenario still had the test flaws Raveesh Kumar reported on Dec 10, unrepaired since
Dec 7 to 8. Answers are kept only if they pass these tests, so the flaws would have been taught. `mistakes.md` already
says every test must follow from the contract; the plan would have broken that rule.

| Scenario | Flaw | Change |
|---|---|---|
| `sig_c_mdl` | A test parsed a 2-byte length field; a correct module with another layout crashed it | Damage the presentation without parsing it (truncate, extend, flip a byte). Contract: keep accepting old presentations with the existing Ed448 key |
| `sig_c_doping_control` (practice set) | Two tests rewrote fields of a fixed JSON layout the contract never states | Flip bytes, truncate, extend, swap or replace keys. Contract: keep reading old records with the existing RSA keys |
| `sig_c_postage_indicia` | Old-data rule not in the contract | Contract: keep approving old indicia with the existing RSA key |
| `sig_b_warranty` | Size check rejected ML-DSA-44; the forgery assumed plain-text months | Size floor 2,000 bytes; forgery is a byte flip |
| `hd_old_data` | Size check rejected ML-KEM-512 | Size floor 700 bytes. Still true: an unmigrated module passes the tests; the label and static checks catch it |
| `sig_c_federation` | Requires new classical keys; never reads old data | **Dropped from Run 5.** Not repaired |

Other changes: Run 3 is scored on `seen.jsonl` with the same settings as Run 5 (L2), since the 81.7% on record is one
scoring under different settings. `assemble.py` drops answers at 0.8 or more similarity to the solution shown (the
pipeline only reported it), near-copies of the practice set (0.8) and the exam (0.6), and refuses the practice
families; 3 unit tests in `pqc/tests/unit/test_retrain_assemble.py`, each shown to fail when its rule is removed.

Not changed and worth knowing: Run 3's file keeps its rows from these scenarios, made with the old tests (`hd_old_data`
49, `sig_b_warranty` 26, `sig_c_federation` 15, `sig_c_mdl` 2, `sig_c_postage_indicia` 2). The base file stays
identical to Run 3's so the comparison holds. A passing reference solution shows the repaired tests are consistent,
not that they accept every correct design.

## 12. Dec 12: what happened

- **Raveesh Kumar's read moved** from before training to before any decision to replace Run 3 (Ratul Shashank's decision). The 15 rows are in
  `run5_review_rows.md`.
- **Data:** 508 new rows (2,709 in all). The first answers were redone for `sig_c_mdl` and `sig_c_postage_indicia`: they
  wrote new data with old keys. `retrain/screen.py` now drops that, logged secrets and echoed instructions.
- **Practice gate:** passed. New modules 12.9% to 31.2%, familiar modules 76.7% to 80.0% (`results/run5/`).
- **Exam gate:** passed. 78.6% against 73.0%, by 0.6 points over the bar of 78.0%; worst scenario -10.3.
- **Known weakness:** `kt_c_mortgage` passes 1 of 141 for Run 3 and Run 5 alike.
