"""The reward for one RL answer: the exam's own grader, plus a little credit for each stage the answer clears.

Pure Python, no Halo import, so it runs and is tested on any machine. `run` executes the hidden tests and is the
only part that touches model-written code: in training it is the Modal sandbox, in tests a fake or trusted gold code.
"""

import io
import pathlib
import sys

PQC = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PQC / "eval"), str(PQC / "datagen")]
import grade  # noqa: E402
import lint  # noqa: E402

# Credit paid on top of the objective for clearing a stage; the objective itself is 1 only if every stage passes.
CREDIT = {"format": 0.05, "label": 0.05, "static": 0.05}
# The failures that withhold each credit: a credit is earned unless the answer failed at that stage or an earlier one.
BLOCKED_BY = {"format": ("parse",), "label": ("parse", "label"), "static": ("parse", "label", "static")}


class GraderOutage(RuntimeError):
    """The sandbox could not run the tests. Not the model's fault, so the episode must not be scored."""


def tests_passed(returncode_ok, junit_xml):
    """The exam's rule: pytest exited cleanly and its report shows tests, with none failed, errored or skipped."""
    return bool(returncode_ok and junit_xml and grade._all_passed(io.StringIO(junit_xml)))


def score(answer, item, run):
    """Grades `answer` against `item`. Returns {objective, shaping, step, reason, slip}.

    objective is the exam's pass or fail. shaping holds the small credits. slip is what the slip check would have
    found, logged and never priced: the system retries a slip, so the policy is not punished twice for it.
    """
    result = grade.grade(answer, item, run=run)
    failed = None if result["ok"] else result["step"]
    shaping = {name: CREDIT[name] * (failed is None or failed not in BLOCKED_BY[name]) for name in CREDIT}
    return {"objective": 1.0 if result["ok"] else 0.0, "shaping": shaping, "step": result["step"],
            "reason": result["reason"], "slip": lint.slip(answer)}
