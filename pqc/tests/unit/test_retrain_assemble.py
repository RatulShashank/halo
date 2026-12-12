import pathlib
import random
import sys

ROOT = pathlib.Path(__file__).parents[2]
sys.path[:0] = [str(ROOT / "retrain"), str(ROOT / "datagen")]
import assemble  # noqa: E402


def read(*parts):
    return ROOT.joinpath(*parts).read_text(encoding="utf-8")


def item(item_id, family, *path):
    return {"id": item_id, "family": family, "role": "signature", "decision": "migrate",
            "contract": ["f() -> None"], "code": read(*path)}


ITEMS = {i["id"]: i for i in (
    item("hd-1", "hd_old_data", "legacy", "hd_old_data.py"),
    item("hd-2", "hd_old_data", "legacy", "hd_old_data__v2.py"),
    item("mdl-1", "sig_c_mdl", "extra", "c", "legacy", "sig_c_mdl.py"),
    item("mortgage-1", "kt_c_mortgage", "extra", "c", "legacy", "kt_c_mortgage.py"),
)}
FAMILIES = {"hd_old_data", "sig_c_mdl", "kt_c_mortgage"}
EXAM = [read("legacy", "sig_firmware_manifest.py")]
PRACTICE = [read("extra", "b", "legacy", "sig_b_payments.py")]


def answer(item_id, n, similarity=0.3, ok=True):
    code = ITEMS[item_id]["code"] + f"\n# answer {n}\n"
    return {"id": item_id, "ok": ok, "model": "teacher", "gold_similarity": similarity,
            "answer": f"```json\n{{}}\n```\n```python\n{code}```"}


def run(answers, base_size=100, practice=PRACTICE):
    return assemble.select([{}] * base_size, ITEMS, answers, FAMILIES, EXAM, practice, random.Random(0))


def test_caps_copies_duplicates_failures_and_held_out_families():
    answers = ([answer("hd-1", n) for n in range(6)] + [answer("hd-1", 0)]
               + [answer("hd-1", 9, similarity=0.95), answer("hd-1", 10, ok=False)]
               + [answer("hd-2", 0), answer("mdl-1", 0), answer("mortgage-1", 0)])
    new, report = run(answers)
    families = sorted(row["_meta"]["family"] for row in new)
    assert families == ["hd_old_data"] * 5 + ["sig_c_mdl"]  # 4 for hd-1 (capped), 1 for hd-2
    assert report["dropped: copy of the solution shown"] == 1
    assert report["dropped: duplicate answer"] == 1
    assert report["new rows by family"]["kt_c_mortgage"] == 0
    assert "kt_c_mortgage" not in report["families with no rows"]
    assert len({row["id"] for row in new}) == len(new)


def test_near_copy_of_a_practice_module_is_dropped():
    new, report = run([answer("hd-2", 0), answer("mdl-1", 0)], practice=PRACTICE + [ITEMS["hd-2"]["code"]])
    assert [row["_meta"]["family"] for row in new] == ["sig_c_mdl"]
    assert report["families with no rows"] == ["hd_old_data"]


def test_new_rows_stay_within_a_fifth_of_the_file():
    new, report = run([answer("hd-1", n) for n in range(4)] + [answer("mdl-1", 0)], base_size=8)
    assert report["new row limit (20% of the final file)"] == 2
    assert len(new) == 2
    assert sorted(row["_meta"]["family"] for row in new) == ["hd_old_data", "sig_c_mdl"]  # taken in turn


sys.path[:0] = [str(ROOT / "retrain")]
import screen  # noqa: E402


def test_logged_secret_is_found_in_a_nested_expression_but_not_under_len():
    assert screen.logs_secret('log.debug("Derived key: %s", base64.b64encode(key).decode())') == "key"
    assert screen.logs_secret('print(shared_secret.hex())') == "shared_secret"
    assert screen.logs_secret('log.debug("sealed %d bytes", len(plaintext))') is None
    assert screen.logs_secret('log.debug("ML-DSA-65 key pair generated")') is None
    assert screen.logs_secret('log.debug("signature %d bytes", len(sig))') is None
    assert screen.logs_secret("def broken(:") is None


OLD_SIGN = """
def issue(priv, data):
    if isinstance(priv, rsa.RSAPrivateKey):
        return priv.sign(data, padding.PKCS1v15(), hashes.SHA256())
    return priv.sign(data)
"""
OLD_SEAL = """
def seal(pub, data):
    if isinstance(pub, rsa.RSAPublicKey):
        return pub.encrypt(data, padding.PKCS1v15())
    return suite.encrypt(data, pub)
"""
READS_ONLY = """
def open_legacy(pem, blob):
    priv = load(pem)
    if isinstance(priv, rsa.RSAPrivateKey):
        return priv.decrypt(blob, padding.PKCS1v15())

def check(pub, data, sig):
    if isinstance(pub, rsa.RSAPublicKey):
        pub.verify(sig, data, padding.PKCS1v15(), hashes.SHA256())
    return True

def issue(priv, data):
    if not isinstance(priv, mldsa.MLDSA65PrivateKey):
        raise TypeError("old keys only read")
    return priv.sign(data, context=b"x")
"""


def test_new_data_written_with_an_old_algorithm_is_found_and_reading_is_not():
    assert "issue signs with a classical private key" == screen.writes_with_old_algorithm(OLD_SIGN)
    assert "seal encrypts for a classical public key" == screen.writes_with_old_algorithm(OLD_SEAL)
    assert screen.writes_with_old_algorithm(READS_ONLY) is None


def test_assembly_drops_answers_that_log_a_secret_or_write_with_an_old_algorithm():
    def with_code(item_id, n, extra):
        base = answer(item_id, n)
        base["answer"] = base["answer"].replace("```\n", "```\n", 1)[:-3] + extra + "\n```"
        return base

    answers = [with_code("hd-1", 0, 'import logging\nlogging.getLogger("x").debug("k %s", derived_key)'),
               with_code("hd-1", 1, OLD_SIGN), with_code("hd-1", 2, OLD_SEAL), answer("hd-1", 3)]
    new, report = run(answers)
    assert len(new) == 1
    assert report["dropped: logs a secret-looking value"] == 1
    assert report["dropped: creates new data with an old algorithm"] == 2


HELPER_SIGN = """
def issue(priv, data):
    if isinstance(priv, ed448.Ed448PrivateKey):
        return _build_old(priv, data)
    return priv.sign(data, context=b"x")
"""
REFUSES_OLD = """
def issue(priv, data):
    if isinstance(priv, rsa.RSAPrivateKey):
        raise TypeError("old private keys cannot create new data")
    return priv.sign(data, context=b"x")
"""


def test_a_branch_that_hands_an_old_key_to_a_helper_is_found_and_a_refusal_is_not():
    assert screen.writes_with_old_algorithm(HELPER_SIGN) == "issue signs with a classical private key"
    assert screen.writes_with_old_algorithm(REFUSES_OLD) is None


def test_an_answer_that_repeats_the_teachers_instruction_is_found():
    assert screen.echoes_hint("Old archives must stay readable, so the module keeps a legacy path.")
    assert not screen.echoes_hint("The module keeps a legacy read path for old archives.")
