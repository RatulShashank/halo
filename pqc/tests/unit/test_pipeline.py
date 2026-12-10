"""The pipeline with a fake model and a fake sandbox: what gets kept, and what the data files hold."""

import argparse
import collections
import json
import pathlib
import random
import sys

import pytest
import yaml

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "eval"), str(ROOT / "datagen")]
import pipeline  # noqa: E402

NAME = "sig_license_keys"
LEGACY = (ROOT / "legacy" / f"{NAME}.py").read_text(encoding="utf-8")
GOLD = (ROOT / "gold" / f"{NAME}.py").read_text(encoding="utf-8")


class Fake:
    max_usd = None

    def __init__(self, answers):
        self.answers = answers

    def ask(self, messages, temperature, seed):
        return self.answers[seed]

    def over_budget(self):
        return False

    def spent(self):
        return ""


def block(code):
    return f"```python\n{code}```\n"


def answer(code):
    report = {"decision": "migrate", "findings": [], "notes": ""}
    return f"```json\n{json.dumps(report)}\n```\n{block(code)}"


def test_legacy_then_teach_then_build(tmp_path):
    ran = []

    def run(pairs):
        ran.extend(pairs)
        return {p: "FAILS" not in p[0] for p in pairs}

    replies = [block(LEGACY), block(GOLD), block("# TODO\n" + LEGACY), block(LEGACY + "# FAILS\n"), "nothing"]
    args = argparse.Namespace(split="train", shard="1/1", families=[NAME], model="fake", per_family=5, modules=None,
                              first=0, out=tmp_path / "legacy.jsonl")
    tally = pipeline.make_legacy(args, Fake(replies), run=run)
    kept = pipeline.read_rows([args.out])
    assert [row["code"] for row in kept] == [LEGACY]
    assert tally["tests failed"] == 1 and len(ran) == 2  # unusable modules never reach the sandbox

    teach = argparse.Namespace(legacy=[args.out], samples=3, model="teacher", out=tmp_path / "answers.jsonl",
                               show_gold=False, retries=0)
    pipeline.make_answers(teach, Fake([answer(GOLD), answer(LEGACY), answer(GOLD + "# FAILS\n")]), run=run)
    graded = pipeline.read_rows([teach.out])
    assert [(r["ok"], r["step"]) for r in graded] == [(True, "done"), (False, "static"), (False, "execution")]

    again = pipeline.make_answers(teach, Fake([]), run=run)
    assert not again, "a rerun must not repeat paid requests"


def test_balance_and_near_copies():
    items = [{"id": f"{role}{n}", "role": role} for role in pipeline.RATIOS for n in range(40)]
    items += [{"id": f"extra{n}", "role": "signature"} for n in range(200)]
    counts = collections.Counter(i["role"] for i in pipeline.balance(items, random.Random(0)))
    assert counts == {"key_transport": 40, "signature": 40, "key_agreement": 24, "mixed": 16, "no_change": 40}

    twins = [{"id": "a", "code": LEGACY}, {"id": "b", "code": LEGACY.replace("priv", "secret_key")},
             {"id": "c", "code": GOLD}]
    assert [i["id"] for i in pipeline.drop_near_copies(twins, 0.8)] == ["a", "c"]
    assert pipeline.drop_near_copies(twins[:1], 0.6, against=[LEGACY]) == []


def test_copies_are_counted_per_family():
    rows = [{"id": "1", "family": "a", "code": LEGACY}, {"id": "2", "family": "a", "code": LEGACY.replace("priv", "k")},
            {"id": "3", "family": "b", "code": LEGACY}]
    assert pipeline.distinct_by_family(rows) == {"a": "1/2 !", "b": "1/1"}


def test_teacher_sees_the_reference_card_and_students_do_not():
    assert "MLDSA65PrivateKey" in pipeline.teacher_system()
    assert "MLDSA65PrivateKey" not in pipeline.chat({"contract": ["f()"], "code": LEGACY})[0]["content"]


def test_build_holds_seen_modules_out_of_training(tmp_path):
    codes = [(ROOT / "legacy" / f"{name}.py").read_text(encoding="utf-8")
             for name in ("sig_license_keys", "sig_firmware_manifest", "kt_file_vault", "kt_config_secrets",
                          "ka_chat_session", "ka_vpn_tunnel", "mx_backup_agent", "mx_document_exchange",
                          "nc_password_store", "nc_api_keys")]
    roles = [r for r in ("signature", "key_transport", "key_agreement", "mixed", "no_change") for _ in range(2)]
    items = [{"id": f"m{n}", "family": f"f{n}", "role": role, "roles": [role], "decision": "migrate",
              "legacy_data": False, "contract": ["f()"], "code": code, "tests": ""}
             for n, (code, role) in enumerate(zip(codes, roles))]
    pipeline.append_rows(tmp_path / "legacy.jsonl", items)
    pipeline.append_rows(tmp_path / "answers.jsonl",
                         [{"id": i["id"], "ok": True, "answer": "x", "model": "t"} for i in items])
    args = argparse.Namespace(legacy=[tmp_path / "legacy.jsonl"], answers=[tmp_path / "answers.jsonl"],
                              eval_legacy=[], general=None, seen=3, out=tmp_path)
    pipeline.build(args)
    seen = {row["id"] for row in pipeline.read_rows([tmp_path / "seen.jsonl"])}
    trained = {row["id"].rsplit("-", 1)[0] for row in pipeline.read_rows([tmp_path / "train_meta.jsonl"])}
    assert len(seen) == 3 and not seen & trained


def test_exam_caps_generated_modules_per_family(tmp_path):
    codes = [(ROOT / "legacy" / f"{name}.py").read_text(encoding="utf-8")
             for name in ("sig_license_keys", "sig_firmware_manifest", "kt_file_vault", "kt_config_secrets",
                          "ka_chat_session", "ka_vpn_tunnel")]
    items = [{"id": f"x{n}", "family": "capped" if n < 4 else "other", "role": "signature", "roles": ["signature"],
              "decision": "migrate", "legacy_data": False, "contract": ["f()"], "code": code, "tests": ""}
             for n, code in enumerate(codes)]
    pipeline.append_rows(tmp_path / "legacy.jsonl", items)
    out = tmp_path / "exam.jsonl"
    pipeline.exam(argparse.Namespace(eval_legacy=[tmp_path / "legacy.jsonl"], per_family=2, out=out))
    kept = collections.Counter(r["family"] for r in pipeline.read_rows([out]) if r["id"].startswith("x"))
    assert kept == {"capped": 2, "other": 2}
    pipeline.exam(argparse.Namespace(eval_legacy=[tmp_path / "legacy.jsonl"], per_family=None, out=out))
    assert sum(r["id"].startswith("x") for r in pipeline.read_rows([out])) == 6


def test_role_hint_names_roles_only_for_modules_to_migrate():
    assert pipeline.role_hint({"decision": "no_change", "role": "no_change"}) == ""
    assert "key_transport, signature" in pipeline.role_hint({"decision": "migrate", "role": "mixed", "roles": None})
    assert "key_agreement" in pipeline.role_hint({"decision": "migrate", "role": "key_agreement"})
    assert "must stay readable" not in pipeline.role_hint({"decision": "migrate", "role": "signature"})
    assert "must stay readable" in pipeline.role_hint({"decision": "migrate", "role": "signature", "legacy_data": True})
    assert "In this module" not in pipeline.chat({"contract": ["f()"], "code": "x"})[0]["content"]


@pytest.mark.parametrize("line, found", [
    ('_logger.debug("pair: %s / %s", priv, pub)', "priv"),
    ('logging.info(f"key {session_key.hex()}")', "session_key"),
    ("print(self.private_key)", "private_key"),
    ('log.info("%d", len(shared_secret))', None),
    ('log.info("%s", private_key.public_key())', None),
    ('log.info("secret rotated for %s", user_id)', None),
    ("verify(priv, data)", None),
    ("log.debug(type(private_key).__name__)", None),
])
def test_logged_secret(line, found):
    assert pipeline.static_check.logged_secret(line) == found


def test_module_counts_follow_the_role_shares():
    found = pipeline.families("train")
    counts = pipeline.modules_per_family(found, argparse.Namespace(per_family=None, modules=1000))
    expected = collections.Counter()
    for name, n in counts.items():
        expected[found[name][0]["role"]] += n * pipeline.KEPT_SHARE
    for role, share in pipeline.RATIOS.items():
        assert 1000 * share <= expected[role] < 1000 * share + len(counts)  # rounding up only
    assert set(pipeline.modules_per_family(found, argparse.Namespace(per_family=7, modules=None)).values()) == {7}


def test_token_budget_stops_without_dollar_reports(monkeypatch):
    monkeypatch.setattr(pipeline.check_access, "load_env", lambda: collections.defaultdict(str))
    client = pipeline.Client("nebius", "m", max_mtokens=0.5)
    client.tokens = 499_999
    assert not client.over_budget()
    client.tokens = 500_000
    assert client.over_budget()


def test_diffie_hellman_modules_carry_the_standard_group():
    p = pipeline.modp_2048()
    hexed = f"{p:X}"
    assert p.bit_length() == 2048 and hexed.startswith("FFFFFFFFFFFFFFFFC90FDAA2") and hexed.endswith("FFFFFFFFFFFFFFFF")
    assert pow(2, p - 1, p) == 1 and pow(2, (p - 1) // 2 - 1, (p - 1) // 2) == 1  # a safe prime
    item = {"contract": ["agree()"], "decision": "migrate"}
    code = "from cryptography.hazmat.primitives.asymmetric import dh\n\ndef agree():\n    return dh, int('{}', 16)\n"
    assert pipeline.rejection(code.format(pipeline.GROUP_HEX), item) is None
    assert pipeline.rejection(code.format("FF" * 256), item) == "Diffie-Hellman without the standard group"


@pytest.mark.parametrize("code, fixed", [
    ("def f(k, m):\n    return AESGCM(k).encrypt(bytes(12), m, None)", True),
    ("NONCE = b'0' * 12\ndef f(k, m):\n    box = ChaCha20Poly1305(k)\n    return box.encrypt(NONCE, m, None)", True),
    ("def f(k, m):\n    nonce = os.urandom(12)\n    return nonce + AESGCM(k).encrypt(nonce, m, None)", False),
    ("def f(pub, m):\n    return SUITE.encrypt(m, pub, info=b'v2')", False),
])
def test_fixed_nonce(code, fixed):
    assert pipeline.static_check.fixed_nonce(code) is fixed


def test_unsafe_ignores_what_the_input_already_did():
    answer = "```python\ndef check(a, b):\n    assert a == b\n```"
    assert pipeline.unsafe(answer, {"code": "def check(a, b):\n    return a == b\n"}) == "check made with assert"
    assert pipeline.unsafe(answer, {"code": "def check(a, b):\n    assert a == b\n"}) is None
    assert pipeline.unsafe("```python\ndef _self_test():\n    assert True\n```", {"code": ""}) is None


def test_no_family_has_its_own_reference_module_rejected():
    """Whatever shape a contract takes (functions or a class), the module it was written from must pass."""
    for items in pipeline.families("train").values():
        for item in items:
            assert pipeline.rejection(item["code"], item) in (None, "Diffie-Hellman without the standard group"), item["id"]


def test_first_numbers_new_modules_after_an_earlier_run(tmp_path):
    args = argparse.Namespace(split="train", shard="1/1", families=[NAME], model="fake", per_family=2, modules=None,
                              first=40, out=tmp_path / "legacy.jsonl")
    pipeline.make_legacy(args, Fake([None] * 40 + [block(LEGACY), block(LEGACY + "# again\n")]),
                          run=lambda pairs: dict.fromkeys(pairs, True))
    assert [row["id"] for row in pipeline.read_rows([args.out])] == [f"{NAME}-fake-040", f"{NAME}-fake-041"]


def test_teacher_non_breaking_hyphens_become_plain_ones(tmp_path):
    path = tmp_path / "legacy.jsonl"
    pipeline.append_rows(path, [{"id": f"{NAME}-x-000", "family": NAME, "role": pipeline.families("train")[NAME][0]["role"],
                                 "decision": "migrate", "roles": None, "legacy_data": False, "contract": ["f()"], "code": LEGACY, "tests": "",
                                 "model": "w", "algorithm": "a", "style": "s"}])
    teach = argparse.Namespace(legacy=[path], samples=1, model="teacher", out=tmp_path / "answers.jsonl",
                               show_gold=False, retries=0)
    pipeline.make_answers(teach, Fake([answer(GOLD + '\n_LABEL = b"a\u2011b"\n')]),
                          run=lambda pairs: dict.fromkeys(pairs, True))
    (row,) = pipeline.read_rows([teach.out])
    assert row["ok"] and "\u2011" not in row["answer"] and 'b"a-b"' in row["answer"]


class Recorder:
    """A fake teacher that answers in order and keeps every conversation it was sent."""
    max_usd = None

    def __init__(self, answers):
        self.answers, self.sent = list(answers), []

    def ask(self, messages, temperature, seed):
        self.sent.append(messages)
        return self.answers.pop(0) if self.answers else None

    def over_budget(self):
        return False

    def spent(self):
        return ""


def one_module(tmp_path):
    path = tmp_path / "legacy.jsonl"
    pipeline.append_rows(path, [{"id": f"{NAME}-x-000", "family": NAME,
                                 "role": pipeline.families("train")[NAME][0]["role"], "decision": "migrate",
                                 "roles": None, "legacy_data": False, "contract": ["f()"], "code": LEGACY,
                                 "tests": "", "model": "w", "algorithm": "a", "style": "s"}])
    return path


def teach_args(tmp_path, show_gold=False, retries=0):
    return argparse.Namespace(legacy=[one_module(tmp_path)], samples=1, model="teacher",
                              out=tmp_path / "answers.jsonl", show_gold=show_gold, retries=retries)


def logged(output):
    """A fake logged sandbox: modules marked FAILS fail with `output`."""
    return lambda pairs: {p: (False, output) if "FAILS" in p[0] else (True, "") for p in pairs}


def test_show_gold_refuses_every_eval_scenario():
    for name in yaml.safe_load((ROOT / "splits.yaml").read_text(encoding="utf-8"))["eval"]:
        with pytest.raises(SystemExit):
            pipeline.training_gold(name)
    with pytest.raises(SystemExit):
        pipeline.training_gold("no_such_scenario")
    assert pipeline.training_gold(NAME) == GOLD


def test_show_gold_refuses_before_any_request(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, "training_gold", lambda family: pipeline.sys.exit("refused"))
    teacher = Recorder([answer(GOLD)])
    with pytest.raises(SystemExit):
        pipeline.make_answers(teach_args(tmp_path, show_gold=True), teacher, run=None, run_logged=None)
    assert teacher.sent == []


def test_show_gold_reaches_the_teacher_only(tmp_path):
    args = teach_args(tmp_path, show_gold=True)
    own = GOLD.replace("def ", "def  ")  # same behaviour, different text
    teacher = Recorder([answer(own)])
    pipeline.make_answers(args, teacher, run=lambda pairs: dict.fromkeys(pairs, True))
    system = teacher.sent[0][0]["content"]
    assert GOLD in system and "Do not copy it" in system
    assert GOLD not in teacher.sent[0][1]["content"]
    (row,) = pipeline.read_rows([args.out])
    assert row["ok"] and row["shown_gold"] and 0 <= row["gold_similarity"] <= 1
    assert "Do not copy" not in row["answer"]


def test_similarity_is_high_for_a_copy_and_lower_for_other_code():
    assert pipeline.similarity(answer(GOLD), GOLD) == 1.0
    assert pipeline.similarity(answer(LEGACY), GOLD) < 0.9
    assert pipeline.similarity("no code", GOLD) is None


def test_off_by_default():
    parser_args = ["teach", "--provider", "nebius", "--model", "m", "--out", "o", "--legacy", "l"]
    import unittest.mock
    with unittest.mock.patch.object(sys, "argv", ["pipeline.py", *parser_args]), \
            unittest.mock.patch.object(pipeline, "Client"), \
            unittest.mock.patch.object(pipeline, "make_answers") as make:
        pipeline.main()
    args = make.call_args.args[0]
    assert args.show_gold is False and args.retries == 0


def test_retry_sends_the_last_40_lines_and_keeps_only_the_final_answer(tmp_path):
    args = teach_args(tmp_path, retries=2)
    output = "\n".join(f"line {n:02d} of the pytest output, long enough to count" for n in range(1, 51))
    first, second = answer(GOLD + "# FAILS\n"), answer(GOLD)
    teacher = Recorder([first, second])
    tally = pipeline.make_answers(args, teacher, run=None, run_logged=logged(output))
    feedback = teacher.sent[1][-1]["content"]
    assert "line 11 " in feedback and "line 50 " in feedback and "line 10 " not in feedback
    assert teacher.sent[1][-2] == {"role": "assistant", "content": first}
    (row,) = pipeline.read_rows([args.out])
    assert row["ok"] and row["attempts"] == 2 and row["answer"] == second
    assert "pytest output" not in json.dumps(row) and "FAILS" not in row["answer"]
    assert tally == {"verified on try 2": 1}


def test_retry_stops_at_the_limit(tmp_path):
    args = teach_args(tmp_path, retries=2)
    failing = answer(GOLD + "# FAILS\n")
    teacher = Recorder([failing] * 5)
    pipeline.make_answers(args, teacher, run=None, run_logged=logged("E   AssertionError"))
    assert len(teacher.sent) == 3
    (row,) = pipeline.read_rows([args.out])
    assert not row["ok"] and row["step"] == "execution" and row["attempts"] == 3


@pytest.mark.parametrize("final, reason", [
    (answer(GOLD + "# E   ValueError: the test expected a refusal here\n"), "repeats the test output"),
    (answer(GOLD + "# fixed after the hidden tests failed\n"), "mentions 'hidden tests'"),
    (answer(GOLD), None),
])
def test_retried_answer_carrying_feedback_is_rejected(tmp_path, final, reason):
    args = teach_args(tmp_path, retries=1)
    teacher = Recorder([answer(GOLD + "# FAILS\n"), final])
    pipeline.make_answers(args, teacher, run=None,
                          run_logged=logged("E   ValueError: the test expected a refusal here"))
    (row,) = pipeline.read_rows([args.out])
    assert (row["ok"], row.get("reason")) == ((True, "pass") if reason is None else (False, reason))
