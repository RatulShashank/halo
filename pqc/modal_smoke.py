"""CPU-only check that Modal works and that the tests and grader pass on Linux. No GPU.

usage: modal run pqc/modal_smoke.py
"""

import pathlib
import subprocess

import modal

HERE = pathlib.Path(__file__).parent
app = modal.App("pqc-smoke")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("cryptography==50.0.1", "pytest", "pyyaml")
    .add_local_dir(HERE, "/pqc", ignore=["**/__pycache__"])
)


@app.function(image=image, cpu=1, memory=2048, timeout=300)
def smoke() -> int:
    for cmd in (
        ["python", "/pqc/reference/card.py"],
        ["python", "-m", "pytest", "-q", "-c", "/pqc/pytest.ini", "/pqc/tests/unit"],
    ):
        code = subprocess.run(cmd).returncode
        if code:
            return code
    return 0


@app.local_entrypoint()
def main() -> None:
    if code := smoke.remote():
        raise SystemExit(code)
    print("smoke test passed")
