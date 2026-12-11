import json
import pathlib
import re
import sys

import pytest

PQC = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(PQC), str(PQC / "eval"), str(PQC / "frontier")]
import quick_test  # noqa: E402
import retry_slips  # noqa: E402


def test_the_committed_file_matches_the_exam_and_shows_no_label_or_test():
    text = quick_test.TESTS.read_text(encoding="utf-8")
    assert text == quick_test.document()
    for item in quick_test.questions().values():
        assert item["id"] not in text and item["family"] not in text and item["tests"] not in text
        assert item["code"] in text
    assert "import pytest" not in text


def test_answers_are_split_by_question_and_a_missing_one_is_an_empty_failure():
    asked = quick_test.questions()
    answers = quick_test.split_answers("Model X, high\n\n### Q02\n\n```json\n{}\n```\n\n## Q01: first\ntext")
    assert answers == {"Q02": "```json\n{}\n```\n", "Q01": "text\n"}
    rows = quick_test.build_rows(answers, asked)
    assert len(rows) == 24 and rows[0]["id"] == asked["Q01"]["id"] and rows[2]["answer"] == ""


def test_a_repeated_or_unknown_question_is_refused():
    with pytest.raises(SystemExit, match="more than once"):
        quick_test.split_answers("### Q01\na\n### Q01\nb")
    with pytest.raises(SystemExit, match="no such question"):
        quick_test.build_rows({"Q25": "x"}, quick_test.questions())


def test_a_saved_answer_survives_the_markdown_round_trip():
    asked = quick_test.questions()
    rows = json.loads((PQC.parent / "results" / "run3_slipcheck.json").read_text(encoding="utf-8"))["rows"]
    ours = {r["id"]: r["answer"] for r in rows if r["seed"] == 0}
    text = "\n\n".join(f"### {name}\n\n{ours[item['id']]}" for name, item in asked.items())
    blocks = re.compile(r"^```.*?^```", re.S | re.M)
    for name, answer in quick_test.split_answers(text).items():
        assert blocks.findall(answer) == blocks.findall(ours[asked[name]["id"]])


def test_the_retry_asks_the_model_it_was_given(monkeypatch):
    seen = []
    monkeypatch.setattr(retry_slips.check_access, "load_env", lambda: {"OPENROUTER_API_KEY": "x"})
    monkeypatch.setattr(retry_slips.run_eval, "ask", lambda args, *a: seen.append((args.model, args.max_tokens)) or
                        {"answer": None, "error": "down", "cost": 0.0})
    rows = [{"id": "a", "seed": 0, "effort": "low", "answer": "```python\nprint(missing)\n```", "finish": "stop"}]
    retry_slips.ask_openrouter(rows, {"a": {}}, [], 1, "lab/other", 32000)
    assert seen == [("lab/other", 32000)]
