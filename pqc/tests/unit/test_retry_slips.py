import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).parents[2]), str(pathlib.Path(__file__).parents[2] / "eval")]
import generate  # noqa: E402
import retry_slips  # noqa: E402

BAD, GOOD = "```python\nprint(missing)\n```", "```python\nprint(1)\n```"


def test_only_replaced_answers_lose_their_verdict():
    rows = [{"id": "a", "seed": 0, "effort": "low", "answer": BAD, "strict": {"ok": False}},
            {"id": "b", "seed": 0, "effort": "low", "answer": GOOD, "strict": {"ok": True}},
            {"id": "c", "seed": 1, "effort": "low", "answer": BAD, "strict": {"ok": False}}]
    asked = []

    def sample(indices, attempt):
        asked.append((attempt, list(indices)))
        return {i: {"answer": GOOD if i == 0 else BAD, "finish": "stop"} for i in indices}

    replies = generate.retry_slips([{"answer": r["answer"], "finish": "stop"} for r in rows], sample, 2)
    merged, changed = retry_slips.merge(rows, replies)
    assert asked == [(1, [0, 2]), (2, [2])]
    assert [r["id"] for r in changed] == ["a"] and merged[0]["answer"] == GOOD and merged[0]["first"] == BAD
    assert merged[1:] == rows[1:]


def test_a_failed_request_keeps_the_first_answer(monkeypatch):
    monkeypatch.setattr(retry_slips.check_access, "load_env", lambda: {"OPENROUTER_API_KEY": "x"})
    monkeypatch.setattr(retry_slips.run_eval, "ask", lambda *a: {"answer": None, "error": "down", "cost": 0.0})
    rows = [{"id": "a", "seed": 0, "effort": "low", "answer": BAD, "finish": "stop"}]
    assert retry_slips.ask_openrouter(rows, {"a": {}}, [], 2) == [{"answer": BAD, "finish": "stop"}]
