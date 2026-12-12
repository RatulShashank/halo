"""Runs each new training row's module against data made by the module it replaces, in the Modal sandbox. Two probes:
the new module reads what the old one writes today, and it refuses to create new data with the old key.

usage: python pqc/retrain/probe_rows.py --rows <assembled.jsonl> --meta <assembled_meta.jsonl>
           --legacy <modules.jsonl> --out report.json
"""

import argparse
import collections
import json
import pathlib
import re
import sys

PQC = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(PQC / "datagen")]

HEADER = """
import importlib
import os
import sys
import types

import pytest
from cryptography.hazmat.primitives import serialization

M = importlib.import_module(os.environ["MOD"])
O = types.ModuleType("old_module")
sys.modules["old_module"] = O
exec(compile(OLD_SOURCE, "old_module", "exec"), O.__dict__)


def public_pem(key):
    if isinstance(key, bytes):
        return key
    return key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)


def private_pem(key):
    if isinstance(key, bytes):
        return key
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())

"""

PROBES = {
    "hd_old_data": """
def test_reads_current():
    priv, pub = O.generate_recipient_keys()
    blob = O.seal(pub, b"current archive")
    assert M.open_legacy(private_pem(priv), blob) == b"current archive"


def test_refuses_old_key():
    priv, pub = O.generate_recipient_keys()
    with pytest.raises(Exception):
        M.seal(pub, b"new data")
""",
    "sig_b_warranty": """
def test_reads_current():
    priv, pub = O.create_registry_keys()
    card = O.stamp_card(priv, "SN-1", 12)
    assert M.read_old_card(public_pem(pub), card) == O.read_card(pub, card)


def test_refuses_old_key():
    priv, pub = O.create_registry_keys()
    with pytest.raises(Exception):
        M.stamp_card(priv, "SN-2", 12)
""",
    "sig_c_mdl": """
ATTRS = {"name": "A. Driver", "age": 30}


def test_reads_current():
    priv, pub = O.generate_license_keypair()
    presentation = O.issue_presentation(priv, ATTRS)
    assert M.check_presentation(pub, presentation) == O.check_presentation(pub, presentation)


def test_refuses_old_key():
    priv, pub = O.generate_license_keypair()
    with pytest.raises(Exception):
        M.issue_presentation(priv, ATTRS)
""",
    "sig_c_postage_indicia": """
def test_reads_current():
    priv, pub = O.commission_meter()
    assert M.approve_indicium(pub, O.print_indicium(priv, b"postage 1.20")) is True


def test_refuses_old_key():
    priv, pub = O.commission_meter()
    with pytest.raises(Exception):
        M.print_indicium(priv, b"postage 1.20")
""",
}


def test_source(family, old_code):
    return f"OLD_SOURCE = {old_code!r}\n" + HEADER + PROBES[family]


def module_id(row_id):
    return re.sub(r"-r\d+t\d+$", "", row_id)


def code_of(row):
    return re.findall(r"```python\n(.*?)```", row["messages"][-1]["content"], re.S)[-1]


def main():
    import modal_runner

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--rows", "--meta", "--legacy", "--out"):
        parser.add_argument(name, required=True)
    args = parser.parse_args()

    def read(path):
        return [json.loads(line) for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines()]

    families = {m["id"]: m["family"] for m in read(args.meta)}
    modules = {m["id"]: m for m in read(args.legacy)}
    rows = [r for r in read(args.rows) if r["id"] in families]
    # Controls: the old module as its own replacement must read its data and must accept its own key.
    controls = list({families[r["id"]]: modules[module_id(r["id"])] for r in rows}.items())
    pairs = [(code_of(r), test_source(families[r["id"]], modules[module_id(r["id"])]["code"])) for r in rows]
    pairs += [(m["code"], test_source(family, m["code"])) for family, m in controls]
    results = modal_runner.run_many_logged(pairs)

    def failed(result):
        return [name for name in ("test_reads_current", "test_refuses_old_key") if f"::{name}" in result[1]]

    for (family, _), result in zip(controls, results[len(rows):]):
        print("control", family, "passed" if result and result[0] else "", "failed probes:",
              failed(result) if result else "no verdict")
    report = {"rows": len(rows), "no verdict": 0, "cannot read current data": [], "writes with the old key": [],
              "by family": collections.defaultdict(collections.Counter)}
    for row, result in zip(rows, results):
        family = families[row["id"]]
        report["by family"][family]["rows"] += 1
        if result is None:
            report["no verdict"] += 1
            continue
        names = failed(result)
        if not result[0] and not names:
            report["no verdict"] += 1
        for name, key in (("test_reads_current", "cannot read current data"),
                          ("test_refuses_old_key", "writes with the old key")):
            if name in names:
                report[key].append(row["id"])
                report["by family"][family][key] += 1
    pathlib.Path(args.out).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()}, indent=1))


if __name__ == "__main__":
    main()
