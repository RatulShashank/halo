"""Smoke test of PQCMigrationEnvironment inside Halo's image on a Modal CPU: reset, step, settle, three answers.

usage: python pqc/rl/smoke_env.py      (CPU only, cents; the model's code runs in Halo's Modal sandbox)
"""
import json
import pathlib
import sys

import modal

REPO = pathlib.Path(__file__).resolve().parents[2]
app = modal.App("pqc-rl-env-smoke")
image = (modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0").entrypoint([])
         .env({"PYTHONPATH": "/workspace"})
         .add_local_dir(REPO / "pqc", "/workspace/pqc", copy=True,
                        ignore=["data", "results", "**/__pycache__", "tests", "independent", "extra", "notes"]))


@app.function(image=image, cpu=2, memory=4096, timeout=1500)
def smoke(cases):
    import subprocess
    import time
    try:
        import modal as m  # noqa: F401
    except ImportError:
        subprocess.run(["uv", "pip", "install", "--system", "modal"], check=True)
    sys.path[:0] = ["/workspace/pqc/rl"]
    import pqc_env
    from halo.configs.grpo_environmental import EnvironmentConfig
    from halo.environments.registry import build_environment
    env = build_environment("pqc_migration", EnvironmentConfig(environment_type="pqc_migration").to_env_config())
    out = []
    for case in cases:
        t = time.time()
        ids, _ = env.reset([case["prompt"]], [{"answer": case["answer"]}])
        step = env.step(ids, [case["reply"]], [{}])[0]
        env.settle(ids)
        info = step.trajectory.info
        out.append({"name": case["name"], "done": step.done, "reward": step.trajectory.total_reward,
                    "components": info.get("reward_components"), "verdict": info.get("verdict"),
                    "invalid": info.get("episode_invalid_reason"), "seconds": round(time.time() - t, 1)})
    return {"system_prompt_chars": len(pqc_env.SYSTEM_PROMPT), "shaping": sorted(env.shaping_components()), "cases": out}


@app.local_entrypoint()
def main():
    sys.path[:0] = [str(REPO / "pqc" / "rl"), str(REPO / "pqc" / "eval")]
    import run_eval
    item = next(i for i in run_eval.family_items(split="train") if i["family"] == "sig_firmware_manifest")
    gold = (REPO / "pqc/gold/sig_firmware_manifest.py").read_text(encoding="utf-8")

    def reply(code, decision="migrate"):
        report = json.dumps({"decision": decision, "findings": [], "notes": ""})
        return f"```json\n{report}\n```\n" + (f"```python\n{code}```\n" if code else "")

    base = {"prompt": run_eval.user_prompt(item), "answer": json.dumps(item)}
    cases = [base | {"name": "gold", "reply": reply(gold)},
             base | {"name": "unmigrated", "reply": reply(item["code"])},
             base | {"name": "wrong_decision", "reply": reply(None, "no_change")},
             base | {"name": "prose", "reply": "I think this is fine."}]
    print(json.dumps(smoke.remote(cases), indent=1, default=str))
