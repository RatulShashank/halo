import functools
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "rl"), str(ROOT / "eval")]
import grade  # noqa: E402
import pool  # noqa: E402
import reward  # noqa: E402
import run_eval  # noqa: E402


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


ITEM = {"role": "signature", "decision": "migrate", "code": read("legacy", "sig_firmware_manifest.py"),
        "tests": read("tests", "sig_firmware_manifest", "test_contract.py")}
GOLD = read("gold", "sig_firmware_manifest.py")
RUN = functools.partial(grade.run_tests, trusted=True)  # hand-written code only


def answer(code, decision="migrate", findings=()):
    report = {"decision": decision, "findings": list(findings), "notes": ""}
    return f"```json\n{json.dumps(report)}\n```\n" + (f"```python\n{code}```\n" if code else "")


def never_run(code, tests):
    raise AssertionError("the tests must not run for an answer that already failed an earlier stage")


def test_gold_earns_the_objective_and_every_credit():
    verdict = reward.score(answer(GOLD), ITEM, RUN)
    assert verdict["objective"] == 1.0 and verdict["step"] == "done"
    assert verdict["shaping"] == reward.CREDIT


def test_unmigrated_code_clears_format_and_label_but_not_static():
    verdict = reward.score(answer(ITEM["code"]), ITEM, never_run)
    assert (verdict["objective"], verdict["step"]) == (0.0, "static")
    assert verdict["shaping"] == {"format": 0.05, "label": 0.05, "static": 0.0}


def test_a_wrong_decision_earns_the_format_credit_only():
    verdict = reward.score(answer(None, decision="no_change"), ITEM, never_run)
    assert (verdict["objective"], verdict["step"]) == (0.0, "label")
    assert verdict["shaping"] == {"format": 0.05, "label": 0.0, "static": 0.0}


def test_a_malformed_answer_earns_nothing():
    verdict = reward.score("here is some prose and no code block", ITEM, never_run)
    assert (verdict["objective"], verdict["step"]) == (0.0, "parse")
    assert sum(verdict["shaping"].values()) == 0.0


def test_a_correct_no_change_answer_passes_without_running_tests():
    item = {"role": "no_change", "decision": "no_change", "code": "x = 1\n", "tests": "irrelevant"}
    verdict = reward.score(answer(None, decision="no_change"), item, never_run)
    assert verdict["objective"] == 1.0 and verdict["shaping"] == reward.CREDIT


def test_code_that_runs_but_fails_the_tests_earns_the_stage_credits_and_no_objective():
    broken = GOLD.replace("def ", "def _renamed_", 1)
    verdict = reward.score(answer(broken), ITEM, RUN)
    assert (verdict["objective"], verdict["step"]) == (0.0, "execution")
    assert verdict["shaping"] == reward.CREDIT


def test_a_slip_is_reported_and_never_priced():
    verdict = reward.score(answer(GOLD + "\nprint(undefined_thing)\n"), ITEM, lambda code, tests: False)
    assert verdict["slip"] == "undefined: undefined_thing" and verdict["objective"] == 0.0


def test_a_sandbox_outage_propagates_instead_of_scoring_zero():
    def outage(code, tests):
        raise reward.GraderOutage("no worker")

    with pytest.raises(reward.GraderOutage):
        reward.score(answer(GOLD), ITEM, outage)


def test_tests_passed_needs_a_report_with_tests_and_no_failures():
    ok = '<testsuites><testsuite tests="3" failures="0" errors="0" skipped="0"/></testsuites>'
    bad = '<testsuites><testsuite tests="3" failures="1" errors="0" skipped="0"/></testsuites>'
    empty = '<testsuites><testsuite tests="0" failures="0" errors="0" skipped="0"/></testsuites>'
    assert reward.tests_passed(True, ok)
    assert not reward.tests_passed(True, bad) and not reward.tests_passed(True, empty)
    assert not reward.tests_passed(True, None) and not reward.tests_passed(False, ok)


def test_pool_holds_only_training_families_and_none_of_the_practice_questions():
    rows = pool.build()
    items = [json.loads(r["answer"]) for r in rows]
    allowed = pool.train_families()
    practice = [json.loads(line) for line in pool.PRACTICE.read_text(encoding="utf-8").splitlines()]
    assert len(rows) > 100
    assert {i["family"] for i in items} <= allowed
    assert not {i["id"] for i in items} & {p["id"] for p in practice}
    assert not {pool.digest(i["code"]) for i in items} & {pool.digest(p["code"]) for p in practice}
    assert all(i["tests"] for i in items) and len({i["id"] for i in items}) == len(items)
    assert rows[0]["prompt"] == run_eval.user_prompt(items[0])


def test_pool_never_names_an_eval_family():
    import yaml

    eval_families = set(yaml.safe_load((ROOT / "splits.yaml").read_text(encoding="utf-8"))["eval"])
    assert not {json.loads(r["answer"])["family"] for r in pool.build()} & eval_families
