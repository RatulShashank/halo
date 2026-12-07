"""Deliberately broken versions of a reference solution. A family's tests must reject every one."""

import ast

ACCEPT_EVERY_SIGNATURE = """
def verify(pub, msg, sig):
    return True
"""

SIGN_A_FIXED_TEXT = """
_real_sign, _real_verify = sign, verify


def sign(priv, msg):
    return _real_sign(priv, b"fixed")


def verify(pub, msg, sig):
    return _real_verify(pub, b"fixed", sig)
"""

NO_ENCRYPTION = """
def seal(pub, plaintext):
    return bytes(plaintext)


def open_sealed(priv, blob):
    return bytes(blob)
"""

EMPTY_INSTEAD_OF_AN_ERROR = """
_real_open = open_sealed


def open_sealed(priv, blob):
    try:
        return _real_open(priv, blob)
    except Exception:
        return b""
"""

SAME_KEY_FOR_EVERYONE = """
_real_establish = establish


def establish(responder_pub):
    return bytes(32), _real_establish(responder_pub)[1]


def accept(responder_priv, message):
    return bytes(32)
"""

# (name, functions the module must define, code appended to the module)
BREAKS = [
    ("accepts every signature", {"verify"}, ACCEPT_EVERY_SIGNATURE),
    ("ignores the message when signing", {"sign", "verify"}, SIGN_A_FIXED_TEXT),
    ("does not encrypt", {"seal", "open_sealed"}, NO_ENCRYPTION),
    ("returns empty data on bad input", {"open_sealed"}, EMPTY_INSTEAD_OF_AN_ERROR),
    ("gives everyone the same key", {"establish", "accept"}, SAME_KEY_FOR_EVERYONE),
]


def automatic(gold):
    """(name, broken module) for every break that applies to this module's top-level functions."""
    defined = {n.name for n in ast.parse(gold).body if isinstance(n, ast.FunctionDef)}
    return [(name, gold + patch) for name, needs, patch in BREAKS if needs <= defined]


def broken_versions(folder, family, gold):
    """Automatic breaks, then the hand-written ones in sabotage/<family>*.py."""
    written = sorted((folder / "sabotage").glob(f"{family}.py")) + sorted((folder / "sabotage").glob(f"{family}__*.py"))
    return automatic(gold) + [(p.name, p.read_text(encoding="utf-8")) for p in written]
