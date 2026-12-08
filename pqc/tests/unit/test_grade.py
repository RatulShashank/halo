import concurrent.futures
import functools
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "eval"), str(ROOT / "datagen")]
import dedup  # noqa: E402
import grade  # noqa: E402
import static_check  # noqa: E402


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


ITEM = {
    "role": "signature",
    "decision": "migrate",
    "code": read("legacy", "sig_firmware_manifest.py"),
    "tests": read("tests", "sig_firmware_manifest", "test_contract.py"),
}
GOLD = read("gold", "sig_firmware_manifest.py")


def answer(code, decision="migrate"):
    report = {"decision": decision, "findings": [], "notes": ""}
    text = f"```json\n{json.dumps(report)}\n```\n"
    return text + (f"```python\n{code}```\n" if code else "")


RUN_OURS = functools.partial(grade.run_tests, trusted=True)  # hand-written code only


def test_gold_passes():
    assert grade.grade(answer(GOLD), ITEM, run=RUN_OURS)["ok"]


def test_untrusted_code_is_refused_outside_a_container(monkeypatch):
    monkeypatch.delenv("PQC_DISPOSABLE", raising=False)
    with pytest.raises(RuntimeError):
        grade.run_tests(GOLD, ITEM["tests"])


def test_exiting_early_is_not_a_pass():
    assert not RUN_OURS("import os\nos._exit(0)\n", ITEM["tests"])


@pytest.mark.parametrize(
    "response, step",
    [
        ("no blocks", "parse"),
        (answer(None, "no_change"), "label"),
        (answer(ITEM["code"]), "static"),
        (answer(GOLD.replace("return False", "return True")), "execution"),
    ],
)
def test_bad_answers_fail_at_the_right_step(response, step):
    assert grade.grade(response, ITEM, run=RUN_OURS)["step"] == step


@pytest.mark.parametrize(
    "code",
    [
        "from cryptography.hazmat.primitives.asymmetric import kyber",
        "from cryptography.hazmat.primitives.asymmetric.mlkem import KyberKey",
        "from cryptography.hazmat.primitives.asymmetric import mlkem\nmlkem.KyberKey.generate()",
    ],
)
def test_invented_names(code):
    assert static_check.check(code, "key_agreement")["reason"].startswith("hallucinated")


def test_plain_import_cannot_hide_rsa():
    code = (
        "import cryptography.hazmat.primitives.asymmetric.rsa\n"
        "from cryptography.hazmat.primitives.asymmetric import mldsa\n"
    )
    assert "vulnerable" in static_check.check(code, "signature")["reason"]


def test_standalone_x25519_is_not_hybrid():
    code = "from cryptography.hazmat.primitives.asymmetric import x25519"
    assert "not hybrid" in static_check.check(code, "key_agreement")["reason"]


def test_finding_role_outside_the_family_fails():
    report = {"decision": "migrate", "findings": [{"role": "key_transport"}], "notes": ""}
    text = answer(GOLD).replace(json.dumps({"decision": "migrate", "findings": [], "notes": ""}), json.dumps(report))
    assert grade.grade(text, ITEM, run=None)["step"] == "label"


def test_renaming_does_not_hide_a_copy():
    original = "def sign(priv, msg):\n    return priv.sign(msg)\n"
    renamed = "def make_tag(key, body):\n    return key.sign(body)\n"
    different = "def add(a, b):\n    total = a + b\n    return total\n"
    assert dedup.jaccard(dedup.shingles(original), dedup.shingles(renamed)) == 1.0
    assert dedup.jaccard(dedup.shingles(original), dedup.shingles(different)) < 0.6


def test_runs_side_by_side_do_not_fail_each_other():
    tests = "import importlib\nimport os\n\nM = importlib.import_module(os.environ['MOD'])\n\n\ndef test_it():\n    assert M.f() == 1\n"
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        verdicts = list(pool.map(lambda _: grade.run_tests("def f():\n    return 1\n", tests, trusted=True), range(48)))
    assert verdicts == [True] * 48
