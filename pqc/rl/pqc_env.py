"""The PQC migration environment: one question in, one answer out, graded by the exam's own grader.

Needs Halo (torch, Linux). The reward logic is in reward.py, which has no Halo import and is tested on any machine.
The model never sees the tests. Its code runs only in Halo's Modal sandbox, with no network.

Register before training: `import pqc_env` calls `register_environment("pqc_migration", ...)`. Launch through
train_rl.py, which does that and then runs Halo's stock script.
"""

import json
import pathlib
import sys
import threading

PQC = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PQC / "rl")]
import reward  # noqa: E402

from halo.environments.episodes.episode_keys import COMPLETED_KEY, CONTEXT_KEY  # noqa: E402
from halo.environments.episodes.episode_scoring import EpisodeGrade  # noqa: E402
from halo.environments.protocols.native_tool_use import NativeToolUseEnvironment  # noqa: E402
from halo.environments.registry import register_environment  # noqa: E402
from halo.environments.sandbox.modal_sandbox import ModalSandbox  # noqa: E402
from halo.environments.tools.definitions import NativeToolRegistry  # noqa: E402

SYSTEM_PROMPT = (PQC / "datagen" / "prompts" / "student.txt").read_text(encoding="utf-8").strip()
CRYPTOGRAPHY = "50.0.1"  # the version the exam's tests run against
TEST_COMMAND = ("MOD=candidate python -I -m pytest -q -p no:cacheprovider -c /dev/null "
                "--junitxml=report.xml test_contract.py")


class PQCMigrationEnvironment(NativeToolUseEnvironment):
    """A tool-free, single-answer environment. An empty or cut-off turn is retried; any other turn is the answer."""

    DEFAULT_MAX_TURNS = 2
    requires_answer = True
    SHAPING_COMPONENTS = ("format", "label", "static")

    def __init__(self, sandbox_cpu: float = 2.0, sandbox_concurrency: int = 8, test_timeout: float = 30.0, **kwargs):
        kwargs.setdefault("system_prompt", SYSTEM_PROMPT)
        super().__init__(tool_registry=NativeToolRegistry(), **kwargs)
        self.sandbox_cpu = sandbox_cpu
        self.sandbox_concurrency = sandbox_concurrency
        self.test_timeout = test_timeout
        self._sandbox = None
        self._sandbox_lock = threading.Lock()

    def sandbox(self):
        """Built on first use, so the environment constructs on a machine with no Modal login."""
        with self._sandbox_lock:
            if self._sandbox is None:
                import modal  # noqa: PLC0415 — only a grading host has it

                image = modal.Image.debian_slim(python_version="3.12").pip_install(f"cryptography=={CRYPTOGRAPHY}", "pytest")
                self._sandbox = ModalSandbox(image=image, cpu=self.sandbox_cpu, memory_mb=4096,
                                             max_concurrency=self.sandbox_concurrency, memory_limit_mb=1024)
            return self._sandbox

    def run_tests(self, code, tests):
        with self.sandbox().open_session() as session:
            result = session.run(TEST_COMMAND, language="bash", timeout=self.test_timeout,
                                 files={"candidate.py": code, "test_contract.py": tests})
            if result.error and not result.timed_out:
                raise reward.GraderOutage(result.error)
            return reward.tests_passed(result.ok, session.read_file("report.xml"))

    def _item(self, trajectory):
        return json.loads((trajectory.info.get(CONTEXT_KEY) or {})["answer"])

    def _grade_episode(self, trajectory, context=None):
        if not trajectory.info.get(COMPLETED_KEY):
            return EpisodeGrade(0.0)
        try:
            verdict = reward.score(trajectory.info.get("final_response", ""), self._item(trajectory), self.run_tests)
        except reward.GraderOutage as outage:
            return self._invalid_grade(trajectory, f"the sandbox could not run the tests: {outage}")
        trajectory.info["verdict"] = verdict
        return EpisodeGrade(verdict["objective"], verdict["shaping"])

    def rollout_metrics(self, trajectory):
        metrics = super().rollout_metrics(trajectory)
        verdict = trajectory.info.get("verdict")
        if verdict:
            metrics["outcome/slip"] = float(verdict["slip"] is not None)
            metrics["outcome/failed_at_execution"] = float(verdict["step"] == "execution")
        return metrics


register_environment("pqc_migration", lambda env_config: PQCMigrationEnvironment(**env_config))
