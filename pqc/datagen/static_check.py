"""Static check of a migrated module. Needs only the standard library."""

import ast
import collections
import json
import pathlib
import re

API = json.loads(
    (pathlib.Path(__file__).parents[1] / "reference" / "api_names.json").read_text(encoding="utf-8")
)["modules"]
VULNERABLE = {"rsa", "ec", "dh", "dsa", "ed25519", "ed448", "x448"}
ROLE_REQUIRES = {"key_transport": {"hpke", "mlkem"}, "key_agreement": {"mlkem"}, "signature": {"mldsa"}}


SECRET = re.compile(r"(?i)(?:^|_)(?:priv(?:ate)?|secret|sk|seed|shared|session_key|kek|dek)(?:_?key)?(?:_?bytes)?$")
LOG_METHODS = {"debug", "info", "warning", "error", "exception", "critical", "log"}


def _names(node):
    """Identifiers whose value an expression exposes; a length, a type or a public key exposes none."""
    if isinstance(node, ast.Call):
        callee = _dotted(node.func)
        if callee and (callee[-1] in ("len", "type") or callee[-1].startswith("public")):
            return
    if isinstance(node, ast.Attribute) and node.attr.startswith("public"):
        return
    if isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, ast.Attribute):
        yield node.attr
    for child in ast.iter_child_nodes(node):
        yield from _names(child)


def logged_secret(code):
    """The first secret-named value passed to print or a logger, or None. Judged by name, so not exhaustive."""
    for node in ast.walk(ast.parse(code)):
        if not isinstance(node, ast.Call):
            continue
        method = isinstance(node.func, ast.Attribute) and node.func.attr in LOG_METHODS
        receiver = _dotted(node.func.value) if method else None
        logs = receiver and "log" in receiver[-1].lower()
        if not (logs or (isinstance(node.func, ast.Name) and node.func.id == "print")):
            continue
        for argument in [*node.args, *(k.value for k in node.keywords)]:
            if found := next((n for n in _names(argument) if SECRET.search(n)), None):
                return found
    return None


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


AEADS = {"AESGCM", "AESCCM", "AESOCB3", "AESGCMSIV", "ChaCha20Poly1305"}


def _is_constant(node, constants):
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (bytes, int))
    if isinstance(node, ast.Name):
        return node.id in constants
    if isinstance(node, ast.BinOp):
        return _is_constant(node.left, constants) and _is_constant(node.right, constants)
    if isinstance(node, ast.Call) and (_dotted(node.func) or [""])[-1] == "bytes":
        return all(_is_constant(a, constants) for a in node.args)
    return False


def _called(node):
    return (_dotted(node.func) or [""])[-1] if isinstance(node, ast.Call) else ""


def fixed_nonce(code):
    """True if an AEAD encrypts with a nonce written into the module, so every message under a key shares it."""
    tree = ast.parse(code)
    assigned = collections.defaultdict(list)
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    assigned[target.id].append(node.value)
    constants = {name for name, values in assigned.items() if all(_is_constant(v, set()) for v in values)}
    ciphers = {name for name, values in assigned.items() if any(_called(v) in AEADS for v in values)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "encrypt":
            owner = node.func.value
            aead = _called(owner) in AEADS or (isinstance(owner, ast.Name) and owner.id in ciphers)
            if aead and node.args and _is_constant(node.args[0], constants):
                return True
    return False


def asserts_in_functions(code):
    """Assert statements in working functions. `python -O` removes them, so a check made with one disappears."""
    found = 0
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.FunctionDef) and not re.search(r"test|demo|^_?main$", node.name):
            found += sum(isinstance(inner, ast.Assert) for inner in ast.walk(node))
    return found


def vulnerable_modules(code):
    return _scan(ast.parse(code))[0] & (VULNERABLE | {"x25519"})
