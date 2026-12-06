"""Checks that each key in .env is accepted. Costs nothing and never prints a key.

--ping also sends one tiny completion to OpenRouter and Nebius (well under $0.001).
"""

import json
import pathlib
import sys
import urllib.error
import urllib.request

OPENROUTER = "https://openrouter.ai/api/v1"
NEBIUS = "https://api.tokenfactory.nebius.com/v1"


def load_env():
    env = {}
    for line in (pathlib.Path(__file__).parents[1] / ".env").read_text(encoding="utf-8-sig").splitlines():
        name, sep, value = line.partition("=")
        if sep and not name.lstrip().startswith("#"):
            env[name.strip()] = value.strip().strip("\"'")
    return env


def call(url, key, body=None):
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "User-Agent": "pqc-access-check"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def report(name, check):
    try:
        print(f"ok    {name}: {check()}")
        return True
    except urllib.error.HTTPError as e:
        print(f"FAIL  {name}: HTTP {e.code}")
    except Exception as e:  # report every service, whatever one of them raises
        print(f"FAIL  {name}: {type(e).__name__}")
    return False


def ping(base, key, model):
    body = {"model": model, "max_tokens": 64, "messages": [{"role": "user", "content": "Reply: ok"}]}
    usage = call(f"{base}/chat/completions", key, body)["usage"]
    return f"{model} answered, {usage['total_tokens']} tokens"


def main():
    env = load_env()
    for name in ("HF_TOKEN", "OPENROUTER_API_KEY", "NEBIUS_API_KEY"):
        if not env.get(name):
            print(f"FAIL  {name} is empty in .env")
    hf, router, nebius = (env.get(n, "") for n in ("HF_TOKEN", "OPENROUTER_API_KEY", "NEBIUS_API_KEY"))

    def hf_check():
        me = call("https://huggingface.co/api/whoami-v2", hf)
        return f"user {me['name']}, token role {me['auth']['accessToken']['role']}"

    def router_check():
        data = call(f"{OPENROUTER}/key", router)["data"]
        return f"used ${data['usage']:.4f}, key limit {data['limit']}, remaining {data['limit_remaining']}"

    models = []

    def nebius_check():
        models.extend(sorted(m["id"] for m in call(f"{NEBIUS}/models", nebius)["data"]))
        return f"{len(models)} models"

    results = [report("Hugging Face", hf_check), report("OpenRouter", router_check),
               report("Nebius", nebius_check)]
    if "--models" in sys.argv:
        print("\n".join(models))
    if "--ping" in sys.argv:
        results.append(report("OpenRouter completion", lambda: ping(OPENROUTER, router, "openai/gpt-oss-20b")))
        small = next((m for m in models if "gpt-oss-20b" in m), None) or next(
            (m for m in models if "gpt-oss" in m), None)
        if small:
            results.append(report("Nebius completion", lambda: ping(NEBIUS, nebius, small)))
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
