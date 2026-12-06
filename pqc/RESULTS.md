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

## P2 onwards

Not started.
