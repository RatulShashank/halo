"""Static check of a migrated module. Needs only the standard library."""

import ast
import json
import pathlib

API = json.loads(
    (pathlib.Path(__file__).parents[1] / "reference" / "api_names.json").read_text(encoding="utf-8")
)["modules"]
VULNERABLE = {"rsa", "ec", "dh", "dsa", "ed25519", "ed448", "x448"}
ROLE_REQUIRES = {"key_transport": {"hpke", "mlkem"}, "key_agreement": {"mlkem"}, "signature": {"mldsa"}}


def _dotted(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None
    return [node.id, *reversed(parts)]


def _scan(tree):
    """Returns (modules used, first invented name or None)."""
    bound, used = {}, []  # local name -> dotted target; dotted targets referenced
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "cryptography":
            for alias in node.names:
                target = f"{node.module}.{alias.name}"
                bound[alias.asname or alias.name] = target
                used.append(target)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] == "cryptography":
                    bound[alias.asname or "cryptography"] = alias.name if alias.asname else "cryptography"
                    used.append(alias.name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            chain = _dotted(node)
            if chain and chain[0] in bound:
                used.append(".".join([bound[chain[0]], *chain[1:]]))

    modules = set()
    for target in used:
        parts = target.split(".")
        path = parts[0]
        for part in parts[1:]:
            if path not in API:  # below a class or function: not checked
                break
            if part not in API[path]:
                return modules, f"{path}.{part}"
            path = f"{path}.{part}"
            if path in API:
                modules.add(part)
    return modules, None


def check(code, role, input_code=None, allow_classical=False):
    """allow_classical: the module must also read data written with the old algorithms."""
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError) as e:
        return {"ok": False, "reason": f"syntax: {e}"}
    modules, invented = _scan(tree)
    if invented:
        return {"ok": False, "reason": f"hallucinated: {invented}"}
    if role == "no_change":
        same = input_code is not None and ast.dump(ast.parse(input_code)) == ast.dump(tree)
        return {"ok": same, "reason": "unchanged" if same else "modified a no_change module"}
    if not allow_classical and (left := modules & VULNERABLE):
        return {"ok": False, "reason": f"vulnerable primitive left: {sorted(left)}"}
    if "x25519" in modules and not {"mlkem", "hpke"} & modules:
        return {"ok": False, "reason": "x25519 without ML-KEM (not hybrid)"}
    if not ROLE_REQUIRES[role] & modules:
        return {"ok": False, "reason": f"role {role} needs one of {sorted(ROLE_REQUIRES[role])}"}
    return {"ok": True, "reason": "pass"}


def vulnerable_modules(code):
    return _scan(ast.parse(code))[0] & (VULNERABLE | {"x25519"})
