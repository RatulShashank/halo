"""Near-duplicate measure for code: token 5-grams of a module with names and comments removed."""

import ast
import builtins
import io
import tokenize


class _Normalise(ast.NodeTransformer):
    def __init__(self, keep):
        self.keep = keep

    def visit_Name(self, node):
        if node.id not in self.keep:
            node.id = "ID"
        return node

    def visit_arg(self, node):
        node.arg, node.annotation = "ID", None
        return node

    def _definition(self, node):
        node.name = "ID"
        body = node.body
        if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
            node.body = body[1:] or [ast.Pass()]
        self.generic_visit(node)
        return node

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _definition


def shingles(code, size=5):
    tree = ast.parse(code)
    if tree.body and isinstance(tree.body[0], ast.Expr) and isinstance(tree.body[0].value, ast.Constant):
        tree.body = tree.body[1:]
    keep = set(dir(builtins))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("cryptography"):
            keep |= {a.asname or a.name for a in node.names}
    source = ast.unparse(_Normalise(keep).visit(tree))
    tokens = [t.string for t in tokenize.generate_tokens(io.StringIO(source).readline) if t.string.strip()]
    return {tuple(tokens[i:i + size]) for i in range(max(len(tokens) - size + 1, 1))}


def jaccard(a, b):
    return len(a & b) / len(a | b)
