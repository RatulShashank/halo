import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).parents[2] / "eval")]
import generate  # noqa: E402
import grade  # noqa: E402
import lint  # noqa: E402

GOOD = "```python\nimport os\n\ndef f(n):\n    return os.urandom(n)\n```"
BAD = "```python\ndef f(k):\n    return AESGCM(k)\n```"


def test_reads_the_blocks_the_grader_reads():
    assert (lint.FENCE.pattern, lint.FENCE.flags) == (grade.FENCE.pattern, grade.FENCE.flags)


def test_slips():
    assert lint.slip(GOOD) is None
    assert "AESGCM" in lint.slip(BAD)
    assert "does not parse" in lint.slip("```python\ndef f(:\n```")
    assert lint.slip('```json\n{"decision": "no_change"}\n```') is None


def test_names_from_every_binding_are_known():
    code = ("import a.b as c, d.e\ntry:\n    pass\nexcept OSError as err:\n    print(err)\n"
            "def g(x, *y, **z):\n    return [c, d, x, y, z, [i for i in y], __file__]\n"
            "match d:\n    case {'k': v, **rest}:\n        print(v, rest)\n    case [*tail]:\n        print(tail)\n")
    assert lint.undefined_names(code) == []


def test_retry_replaces_only_slipped_answers_and_keeps_the_first():
    asked = []

    def sample(indices, attempt):
        asked.append((list(indices), attempt))
        return {i: {"answer": GOOD if attempt == 2 else BAD, "finish": "stop"} for i in indices}

    replies = [{"answer": GOOD, "finish": "stop"}, {"answer": BAD, "finish": "stop"}]
    out = generate.retry_slips(replies, sample, 2)
    assert asked == [([1], 1), ([1], 2)]
    assert "first" not in out[0]
    assert out[1] == {"answer": GOOD, "finish": "stop", "first": BAD, "tries": 3}


def test_original_stands_when_no_try_is_clean():
    bad = {"answer": BAD, "finish": "stop"}
    assert generate.retry_slips([bad], lambda ids, n: {i: {"answer": "```python\n(\n```"} for i in ids}, 1) == [bad]
