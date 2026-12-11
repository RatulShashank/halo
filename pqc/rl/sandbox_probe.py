"""Probe: can Halo's ModalSandbox grade our modules (cryptography 50.0.1 + pytest)? Runs in a Modal CPU function."""
import json, pathlib, sys, time
import modal

REPO = pathlib.Path("E:/Halo-Hackathon")
app = modal.App("pqc-sandbox-probe")
image = (modal.Image.from_registry("public.ecr.aws/whitecircle/halo:hopper-1.3.0").entrypoint([])
         .env({"PYTHONPATH": "/workspace"}))


@app.function(image=image, cpu=2, memory=4096, timeout=1500)
def probe(cases, extra_checks):
    import concurrent.futures as cf, subprocess
    try:
        import modal as m
    except ImportError:
        subprocess.run(["uv", "pip", "install", "--system", "modal"], check=True)
        import modal as m
    out = {"modal_version": m.__version__}
    from halo.environments.sandbox.modal_sandbox import ModalSandbox
    img = m.Image.debian_slim(python_version="3.12").pip_install("cryptography==50.0.1", "pytest")
    t0 = time.time()
    ex = ModalSandbox(image=img, cpu=2.0, memory_mb=4096, max_concurrency=2, memory_limit_mb=1024)
    out["construct_s"] = round(time.time() - t0, 1)
    cmd = "MOD=candidate python -I -m pytest -q -p no:cacheprovider -c /dev/null test_contract.py"

    def grade(case):
        t = time.time()
        with ex.open_session() as s:
            r = s.run(cmd, language="bash", timeout=30.0,
                      files={"candidate.py": case["code"], "test_contract.py": case["tests"]})
        return {"id": case["id"], "expect": case["expect"], "ok": r.ok, "rc": r.returncode, "timed_out": r.timed_out,
                "error": r.error, "s": round(time.time() - t, 2), "tail": (r.stdout + r.stderr)[-300:]}

    t0 = time.time(); first = grade(cases[0]); out["first_run_s"] = round(time.time() - t0, 1); out["first"] = first
    t0 = time.time()
    with cf.ThreadPoolExecutor(4) as pool:
        results = list(pool.map(grade, cases))
    out["batch_wall_s"] = round(time.time() - t0, 1); out["batch_n"] = len(cases)
    out["agree"] = sum(r["ok"] == r["expect"] for r in results)
    out["disagree"] = [r for r in results if r["ok"] != r["expect"]]
    out["per_run_s"] = sorted(r["s"] for r in results)
    out["tail_sample"] = results[0]["tail"]
    checks = {}
    with ex.open_session() as s:
        for name, script in extra_checks.items():
            r = s.run(script, language="bash", timeout=15.0)
            checks[name] = {"ok": r.ok, "rc": r.returncode, "out": (r.stdout + r.stderr)[-200:], "error": r.error}
    out["checks"] = checks
    ex.close()
    return out


@app.local_entrypoint()
def main():
    sys.path[:0] = [str(REPO / "pqc" / "eval")]
    import grade
    items = {i["id"]: i for i in map(json.loads, open(REPO / "pqc/data/built2/seen.jsonl", encoding="utf-8"))}
    rows = []
    for f in ("seen_t03", "seen_t07"):
        rows += json.load(open(REPO / f"results/dev/{f}.json", encoding="utf-8"))["rows"]
    cases, seen_ids = [], set()
    for r in rows:
        key = (r["id"], r["seed"], r["answer"][:40])
        if r["strict"]["ok"] is True and items[r["id"]]["decision"] == "migrate":
            exp = True
        elif r["strict"]["ok"] is False and r["strict"]["step"] == "execution":
            exp = False
        else:
            continue
        try:
            _, code = grade.parse(r["answer"])
        except ValueError:
            continue
        cases.append({"id": r["id"], "code": code, "tests": items[r["id"]]["tests"], "expect": exp})
    ok = [c for c in cases if c["expect"]][:10]; bad = [c for c in cases if not c["expect"]][:10]
    cases = ok + bad
    print("cases", len(ok), "expected pass,", len(bad), "expected fail")
    extra = {"network": "python -c \"import socket;socket.create_connection(('1.1.1.1',443),timeout=4);print('NETWORK OPEN')\"",
             "env_secrets": "env | grep -i -E 'token|key|secret' | head -3; echo done",
             "cryptography": "python -c \"import cryptography;print(cryptography.__version__)\"",
             "mlkem": "python -c \"from cryptography.hazmat.primitives.asymmetric import mlkem;print('mlkem ok')\""}
    print(json.dumps(probe.remote(cases, extra), indent=1))
