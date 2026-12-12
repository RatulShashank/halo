"""One grading function, shared by data verification and the eval.

parse -> label match -> static check -> execution of the hidden tests.
Execution runs model-written code, and the subprocess limits here are not a
sandbox. run_tests therefore refuses to run unless it is inside a disposable
container (PQC_DISPOSABLE=1) or the caller vouches for the code (trusted=True).
"""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).parents[1] / "datagen"))
import static_check  # noqa: E402

ROLES = {"key_transport", "key_agreement", "signature", "symmetric", "hash", "kdf", "random"}
FENCE = re.compile(r"^```(\w+)[ \t]*\n(.*?)^```[ \t]*$", re.S | re.M)


def parse(answer):
    """Returns (report, code or None). Raises ValueError on a malformed answer."""
    blocks = FENCE.findall(answer)
    reports = [b for lang, b in blocks if lang == "json"]
    codes = [b for lang, b in blocks if lang == "python"]
    if len(reports) != 1:
        raise ValueError(f"need exactly one json block, got {len(reports)}")
    report = json.loads(reports[0])
    if not isinstance(report, dict) or report.get("decision") not in ("migrate", "no_change"):
        raise ValueError("decision must be migrate or no_change")
    findings = report.get("findings")
    if not isinstance(findings, list) or not isinstance(report.get("notes"), str):
        raise ValueError("findings must be a list and notes a string")
    for f in findings:
        if not isinstance(f, dict) or f.get("role") not in ROLES:
            raise ValueError("every finding needs a known role")
    if len(codes) != (1 if report["decision"] == "migrate" else 0):
        raise ValueError("python block required if and only if migrating")
    return report, codes[0] if codes else None


def _limit_memory():
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))


def _all_passed(report):
    """A module that exits the process early leaves no report, whatever the exit code says."""
    try:
        suites = list(ET.parse(report).iter("testsuite"))
        total = sum(int(s.get("tests")) for s in suites)
        bad = sum(int(s.get(k)) for s in suites for k in ("failures", "errors", "skipped"))
    except (OSError, ET.ParseError, TypeError, ValueError):
        return False
    return total > 0 and bad == 0


def run_tests(code, tests, timeout=30, trusted=False):
    """True if the test source passes against the module source."""
    return run_tests_logged(code, tests, timeout, trusted)[0]


def run_tests_logged(code, tests, timeout=30, trusted=False):
    """(passed, pytest's output) for the test source against the module source."""
    if not trusted and os.environ.get("PQC_DISPOSABLE") != "1":
        raise RuntimeError("refusing to run untrusted code outside a disposable container")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "candidate.py").write_text(code, encoding="utf-8")
        (tmp / "test_contract.py").write_text(tests, encoding="utf-8")
        cmd = [sys.executable, "-I", "-m", "pytest", "-q", "-p", "no:cacheprovider",
               "--rootdir", str(tmp), "--confcutdir", str(tmp), "-c", os.devnull, "--junitxml", str(tmp / "report.xml"),
               "test_contract.py"]
        if os.name == "posix" and shutil.which("unshare"):
            if subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode == 0:
                cmd = ["unshare", "-rn", *cmd]
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "TEMP", "TMP") if k in os.environ}
        env["MOD"] = "candidate"
        # an image's own pytest plugins can need a network the tests do not get (rerunfailures binds a port)
        env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
        try:
            done = subprocess.run(
                cmd, cwd=tmp, env=env, capture_output=True, timeout=timeout,
                preexec_fn=_limit_memory if os.name == "posix" else None,
            )
        except subprocess.TimeoutExpired:
            return False, f"the tests did not finish within {timeout} seconds"
        output = (done.stdout + done.stderr).decode("utf-8", errors="replace")
        return done.returncode == 0 and _all_passed(tmp / "report.xml"), output


def static_verdict(code, item):
    """The static check over every role the item needs."""
    default = ["key_transport", "signature"] if item["role"] == "mixed" else [item["role"]]
    for role in item.get("roles") or default:
        result = static_check.check(code, role, allow_classical=item.get("legacy_data", False))
        if not result["ok"]:
            return result
    return {"ok": True, "reason": "pass"}


SAFE_ROLES = {"symmetric", "hash", "kdf", "random"}


def allowed_roles(item):
    """Roles a finding may name: the family's vulnerable roles, plus the safe ones."""
    if item["decision"] == "no_change":
        return SAFE_ROLES
    default = ["key_transport", "signature"] if item["role"] == "mixed" else [item["role"]]
    return SAFE_ROLES | set(item.get("roles") or default)


def grade(answer, item, run=run_tests):
    """item: {role, decision, code, tests}. Returns {ok, step, reason}.

    run(code, tests) executes the hidden tests. Pass None to stop after the static steps.
    """

    def fail(step, reason):
        return {"ok": False, "step": step, "reason": reason}

    try:
        report, code = parse(answer)
    except ValueError as e:
        return fail("parse", str(e))
    if report["decision"] != item["decision"]:
        return fail("label", f"decision {report['decision']}, expected {item['decision']}")
    if wrong := {f["role"] for f in report["findings"]} - allowed_roles(item):
        return fail("label", f"finding role not in this family: {sorted(wrong)}")
    if item["decision"] == "no_change":
        return {"ok": True, "step": "done", "reason": "pass"}
    result = static_verdict(code, item)
    if not result["ok"]:
        return fail("static", result["reason"])
    if code.count("\n") > 3 * item["code"].count("\n") + 30:
        return fail("size", "migrated module is over three times the legacy length plus 30 lines")
    if run and not run(code, item["tests"]):
        return fail("execution", "hidden tests failed")
    return {"ok": True, "step": "done", "reason": "pass"}
