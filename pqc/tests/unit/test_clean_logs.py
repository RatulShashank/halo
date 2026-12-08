import json
import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).parents[2])]
import clean_logs  # noqa: E402


def test_cleaned_session_holds_nothing_private(monkeypatch, tmp_path):
    token = "hf_" + "a1B2" * 8
    row = {"type": "user", "cwd": r"C:\Users\jdoe\proj", "content": [
        {"type": "text", "text": f"I am Jane Doe, jane@mail.org, token {token}, log in /home/jdoe/x"},
        {"type": "image", "source": {"data": "QUJD" * 300}},
        {"type": "text", "text": "Co-Authored-By: <noreply@anthropic.com>", "signature": "Zm9v" * 200}]}
    source = tmp_path / "in"
    (source / "memory").mkdir(parents=True)
    (source / "memory" / "private.md").write_text("never copied", encoding="utf-8")
    (source / "s.jsonl").write_text(json.dumps(row) + "\n", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["x", str(source), "--out", str(tmp_path / "out"), "--hide", "Jane Doe"])
    clean_logs.main()
    assert [p.name for p in (tmp_path / "out").rglob("*") if p.is_file()] == ["s.jsonl"]
    text = (tmp_path / "out" / "s.jsonl").read_text(encoding="utf-8")
    for private in ("jdoe", "Jane Doe", "jane@mail.org", token, "QUJDQUJD", "Zm9vZm9v"):
        assert private not in text
    assert "noreply@anthropic.com" in text and json.loads(text)["type"] == "user"
