"""Finds slips in a written module from its text alone: code that does not parse, or names nothing defines.

Reads only the answer. It never runs the code and never sees the hidden tests, the gold or the item's labels.
"""

import ast
import builtins
import re

FENCE = re.compile(r"^```(\w+)[ \t]*\n(.*?)^```[ \t]*$", re.S | re.M)  # the same blocks grade.py reads
MODULE_NAMES = {"__file__", "__name__", "__doc__", "__package__", "__spec__"}


def undefined_names(code):
    """Names the module reads that no import, assignment, argument or definition anywhere in it provides.

    Scope is ignored, so a local name used in another function is missed, never wrongly reported.
    Raises SyntaxError on code that does not parse.
    """
    defined, used = set(dir(builtins)) | MODULE_NAMES, set()
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
            defined.add(node.name)
        elif isinstance(node, ast.arg):
            defined.add(node.arg)
        elif isinstance(node, ast.Import | ast.ImportFrom):
            if any(alias.name == "*" for alias in node.names):
                return []
            defined.update((alias.asname or alias.name).split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ExceptHandler | ast.MatchAs | ast.MatchStar) and node.name:
            defined.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            defined.add(node.rest)
        elif isinstance(node, ast.Name):
            (used if isinstance(node.ctx, ast.Load) else defined).add(node.id)
    return sorted(used - defined)


def slip(answer):
    """What is wrong with the answer's python block, or None. An answer without one has nothing to check."""
    for language, code in FENCE.findall(answer or ""):
        if language != "python":
            continue
        try:
            if names := undefined_names(code):
                return f"undefined: {', '.join(names)}"
        except (SyntaxError, ValueError) as e:
            return f"does not parse: {e}"
    return None
