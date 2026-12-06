import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).parents[2]
sys.path.insert(0, str(ROOT / "datagen"))
import seed_extract  # noqa: E402


def test_keeps_one_copy_of_vulnerable_modules_only(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    legacy = (ROOT / "legacy" / "kt_file_vault.py").read_text(encoding="utf-8")
    (src / "a.py").write_text(legacy, encoding="utf-8")
    (src / "copy.py").write_text(legacy, encoding="utf-8")
    safe = (ROOT / "legacy" / "nc_password_store.py").read_text(encoding="utf-8")
    (src / "safe.py").write_text(safe, encoding="utf-8")
    out = tmp_path / "seeds.jsonl"
    seed_extract.main(src, out)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]
    assert [(r["mods"], r["role_guess"]) for r in rows] == [(["rsa"], "key_transport")]
