import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parents[2] / "datagen"))
import seeds  # noqa: E402


def test_cards_hold_names_and_never_code():
    code = """from cryptography.hazmat.primitives.asymmetric import rsa
class Vault:
    def stamp(self, key):
        return key.sign(b"private-literal")
"""
    card = seeds.describe(code)
    assert (card["algorithms"], card["operations"], card["classes"], card["functions"]) == (
        ["rsa"], ["sign"], ["Vault"], ["stamp"])
    assert "private-literal" not in str(card)
    assert seeds.describe("import os") is None and seeds.describe("def (") is None
