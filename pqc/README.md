# PQC Migration Advisor

Post-training `openai/gpt-oss-20b` with Halo to migrate Python code that uses `cryptography` to
post-quantum algorithms, and to leave safe code alone. Built for the White Circle Halo Competition.

## Setup

```bash
uv venv -p 3.12 .venv
uv pip install -p .venv -r pqc/requirements.txt
```

## Checks

```bash
python pqc/reference/card.py        # every API call on the reference card
python -m pytest -q -c pqc/pytest.ini pqc/tests/unit
```

Grading executes model-written code, so it refuses to run unless `PQC_DISPOSABLE=1` is set. Set it
only inside a disposable container.

## Layout

| Path | Holds |
|---|---|
| `reference/` | Runnable API card; the name list the static checker reads |
| `guide.html` | Visual explanation of the method and where we are |
| `TEAM_TASKS.md`, `SEEDS.md` | Who does what; which sources each teammate reads |
| `check_family.py` | Checks a teammate's families |
| `train_modal.py` | Checks and runs training on Modal |
| `coverage.csv` | What each of the first 40 families covers |
| `datagen/pipeline.py` | Makes the training, eval and familiar-scenario data |
| `extra/`, `independent/` | Families written by teammates (training, eval) |
| `scenarios/`, `splits.yaml` | One spec per family; the fixed train and eval split |
| `legacy/`, `gold/` | Hand-written module before and after migration |
| `tests/<family>/` | Behaviour tests that must pass on both |
| `datagen/` | Idea cards from real code, prompts, static check, Modal sandbox for model-written code |
| `eval/` | Grading shared by data verification and the eval |
| `notes/runlog.md` | Every job: cost, result, decision |

The training config is `competition/pqc-sft.yaml`. Results so far: [RESULTS.md](RESULTS.md). Contributor guide: [AGENTS.md](AGENTS.md).

## Eval (v0)

```bash
python pqc/eval/run_eval.py --model openai/gpt-oss-20b --effort low medium --execute modal --out results/probe.json
```
