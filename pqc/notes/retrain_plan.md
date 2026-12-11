# Run 5: one targeted retrain

Status: **plan only. Nothing here has run and nothing is committed to GPU spend.** Written Dec 11 evening IST. Costs and
chances are the lead's estimates unless a line says it was measured. Run 3 stays the submission until this plan's gates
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
interface contract and the old code. B's read of the scenarios found that the contracts of `sig_c_mdl`,
`sig_c_postage_indicia`, `sig_c_doping_control` and `sig_c_federation` do not say old data must stay readable. Only
`sig_b_warranty` and `hd_old_data` do. So **without C's three open contract lines, rows from four of the five targeted
scenarios show the model a correct answer for a requirement its prompt never states.**

- C's branch is 13 commits behind `work` and has not been merged since Dec 10 at 18:43 IST.
- If C's lines are not merged by the time generation starts, generate only for `hd_old_data` and `sig_b_warranty`, and
  say in the report that the other three were left out for this reason.

## 4. The data

**Base:** Run 3's exact file, `built2/train_v2.jsonl` (2,201 rows). Not rebuilt: the `build` command would draw a new
practice set and new role quotas.

**New rows (added on top):**

| Scenario | New modules asked for | Notes |
|---|---|---|
| `hd_old_data` | 40 | |
| `sig_b_warranty` | 40 | |
| `sig_c_federation` | 40 | needs its contract line |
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
| 1 | Tell C to pull `work`, merge, and push the three contract lines. Tell B to read 15 new rows when ready (not the exam) | lead | tonight | free |
| 2 | Write `pqc/retrain/assemble.py`: adds the new rows to `train_v2.jsonl` with the caps and near-copy removal, writes a report | lead | tonight | free |
| 3 | Generate the 40 held-out practice modules, and score Run 3 on them (three seeds) | lead | tonight | about $2 |
| 4 | **Stop point 1:** small run, 5 modules per scenario. Continue only if at least 6 in 10 modules are kept and 3 in 10 answers verify | lead | Dec 12 early | under $1 |
| 5 | Full generation, 40 modules per scenario, up to 8 answers each | lead | Dec 12 early | about $3 on Nebius |
| 6 | **Stop point 2:** at least 120 new rows pass, and B finds the 15 read by hand are not copies of the shown solutions and do nothing unsafe | lead + B | Dec 12 morning | free |
| 7 | Assemble, then `modal run pqc/train_modal.py::check` (CPU) to render every row as training will | lead | Dec 12 morning | cents |
| 8 | Train Run 5a from the untrained model with Run 3's settings, **new names only**: `pqc-gptoss-20b-full5`, 3 epochs. The run guard refuses a folder that already holds files | lead | Dec 12 morning | about $5 to $6 (Run 3 was estimated at that) |
| 9 | **Stop point 3:** score on the practice set (`seen.jsonl` and the hard 40), three seeds, slip check on | lead | Dec 12 midday | about $4 |
| 10 | If it passes: score the exam, three seeds, slip check on | lead | Dec 12 afternoon | about $9 |
| 11 | If it passes: the general guard (section 7), then writeup, manifest and upload | lead | Dec 12 evening | about $8 |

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
| C's contract lines are missing, so the prompts never state the old-data rule | Section 3: generate for two scenarios only, and say so |
| Too few verified answers (under 120 new rows) | Stop. Do not pad with easy rows: Run 4b showed that hurts |
| The teacher copies the shown solution | The `hint_leak` check, near-copy removal and B's hand reading. Reject, never patch |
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
