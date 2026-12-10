import json
import pathlib
import sys

import pytest

sys.path[:0] = [str(pathlib.Path(__file__).parents[2] / "eval")]
import generate  # noqa: E402
import profiles  # noqa: E402
import score  # noqa: E402


def test_released_model_answer_is_its_final_channel():
    text = f"<|channel|>analysis<|message|>think<|end|>{generate.FINAL}answer<|return|><|endoftext|>"
    assert generate.parse_reply(text, trained=False) == ("answer", "stop")
    assert generate.parse_reply("<|channel|>analysis<|message|>still thinking", trained=False) == ("", "length")
    assert generate.parse_reply("answer<|return|>pad", trained=True) == ("answer", "stop")


def test_scoring_refuses_to_run_code_without_the_flag(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["score.py", "--model", generate.BASE])
    with pytest.raises(SystemExit):
        score.main()
    assert "--disposable-container" in capsys.readouterr().err


def test_command_reports_a_pass_rate(monkeypatch, tmp_path, capsys):
    item = {"id": "nc-1", "family": "nc", "role": "no_change", "decision": "no_change", "contract": ["f()"],
            "code": "def f():\n    return 1\n", "tests": ""}
    data = tmp_path / "items.jsonl"
    data.write_text(json.dumps(item) + "\n", encoding="utf-8")
    seen = {}

    def fake(model, requests, template, batch_size, *sampling, **options):
        seen.update(template=template, prompt=requests[0]["messages"][1]["content"])
        return [{"answer": "not the answer format", "finish": "stop"}]

    monkeypatch.setattr(generate, "generate", fake)
    monkeypatch.setenv("PQC_DISPOSABLE", "")
    monkeypatch.setattr(sys, "argv", ["score.py", "--model", "someone/trained", "--data", str(data),
                                      "--out", str(tmp_path / "r.json"), "--disposable-container"])
    score.main()
    last = capsys.readouterr().out.strip().splitlines()[-1]
    assert json.loads(last.removeprefix("PQC_SCORE ")) == {
        "model": "someone/trained", "seed": 0, "items": 1, "unscored": 0, "pass_rate": 0.0}
    assert seen["template"] and "def f()" in seen["prompt"]


def test_a_sample_is_spread_over_the_file_and_never_changes():
    items = {f"i{n}": n for n in range(215)}
    sample = score.evenly_spaced(items, 24)
    assert len(sample) == 24 and sample == score.evenly_spaced(items, 24)
    steps = [b - a for a, b in zip(list(sample.values()), list(sample.values())[1:])]
    assert set(steps) <= {8, 9} and max(sample.values()) >= 205
    assert score.evenly_spaced(items, 215) == items
    for wrong in (0, 216):
        with pytest.raises(ValueError):
            score.evenly_spaced(items, wrong)


def test_generation_module_imports_when_copied_alone():
    # the Modal image holds only this file, near the filesystem root
    source = pathlib.Path(generate.__file__).read_text(encoding="utf-8")
    exec(compile(source, "generate.py", "exec"), {"__file__": str(pathlib.Path("/generate.py"))})


def test_a_batch_that_does_not_fit_is_halved_and_nothing_is_skipped():
    import generate

    done = []

    def run(batch, start):
        if len(batch) > 3:
            raise MemoryError
        done.extend(batch)

    generate.in_batches(list(range(20)), 8, run, MemoryError)
    assert done == list(range(20))
