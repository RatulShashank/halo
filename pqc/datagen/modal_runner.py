"""Runs model-written modules against their tests in throwaway Modal containers.

Each candidate gets its own container with no network, no secrets and no access to
other Modal resources. Nothing from a candidate runs on the machine that calls this.

From Python:   run_many([(code, tests), ...]) -> [True | False | None, ...]
               run_many_logged(pairs) -> [(True | False, pytest output) | None, ...]
Self-check:    modal run pqc/datagen/modal_runner.py
"""

import pathlib
import sys

import modal

PQC = pathlib.Path(__file__).resolve().parent.parent
FILES = ("eval/grade.py", "datagen/static_check.py", "reference/api_names.json")

image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "cryptography==50.0.1", "pytest"
).env({"PQC_DISPOSABLE": "1"})
for name in FILES:
    image = image.add_local_file(PQC / name, f"/pqc/{name}")

app = modal.App("pqc-sandbox")


@app.function(
    image=image,
    cpu=1,
    memory=3072,
    timeout=90,
    retries=0,
    max_containers=20,
    block_network=True,
    restrict_modal_access=True,
    single_use_containers=True,
)
def run_candidate(code: str, tests: str) -> bool:
    sys.path.insert(0, "/pqc/eval")
    import grade

    return grade.run_tests(code, tests)


@app.function(
    image=image,
    cpu=1,
    memory=3072,
    timeout=90,
    retries=0,
    max_containers=20,
    block_network=True,
    restrict_modal_access=True,
    single_use_containers=True,
)
def run_candidate_logged(code: str, tests: str) -> tuple:
    sys.path.insert(0, "/pqc/eval")
    import grade

    return grade.run_tests_logged(code, tests)


def run_many_logged(pairs):
    """Like run_many, with pytest's output: [(True | False, output) | None, ...]."""
    pairs = list(pairs)
    if not pairs:
        return []
    codes, tests = zip(*pairs)
    with app.run():
        return [
            tuple(r) if isinstance(r, (tuple, list)) and isinstance(r[0], bool) else None
            for r in run_candidate_logged.map(codes, tests, return_exceptions=True)
        ]


def _collect(pairs):
    if not pairs:
        return []
    codes, tests = zip(*pairs)
    # None means the container itself failed: not a verdict on the code, so retry or report it.
    return [
        r if isinstance(r, bool) else None
        for r in run_candidate.map(codes, tests, return_exceptions=True)
    ]


def run_many(pairs):
    """pairs: [(module source, test source)]. Returns one verdict per pair, in order."""
    with app.run():
        return _collect(list(pairs))


PROBE_TEST = """
import importlib
import os

M = importlib.import_module(os.environ["MOD"])


def test_probe():
    assert M.blocked()
"""

NETWORK_PROBE = """
import socket


def blocked():
    try:
        socket.create_connection(("1.1.1.1", 443), timeout=5).close()
    except OSError:
        return True
    return False
"""

SECRET_PROBE = """
import os


def blocked():
    names = ("HF_TOKEN", "NEBIUS_API_KEY", "OPENROUTER_API_KEY", "MODAL_TOKEN_SECRET")
    return not any(name in os.environ for name in names)
"""

ENDLESS_LOOP = "while True:\n    pass\n"


@app.local_entrypoint()
def main() -> None:
    def read(*parts):
        return PQC.joinpath(*parts).read_text(encoding="utf-8")

    tests = read("tests", "sig_firmware_manifest", "test_contract.py")
    gold = read("gold", "sig_firmware_manifest.py")
    cases = {
        "gold passes": ((gold, tests), True),
        "broken verify fails": ((gold.replace("return False", "return True"), tests), False),
        "network is blocked": ((NETWORK_PROBE, PROBE_TEST), True),
        "no API keys inside": ((SECRET_PROBE, PROBE_TEST), True),
        "endless loop fails": ((ENDLESS_LOOP, tests), False),
    }
    verdicts = _collect([pair for pair, _ in cases.values()])
    wrong = 0
    for (name, (_, expected)), got in zip(cases.items(), verdicts):
        wrong += got is not expected
        print(f"{'ok  ' if got is expected else 'FAIL'}  {name} (got {got})")
    if wrong:
        raise SystemExit(f"{wrong} sandbox check(s) failed")
