"""The pinned backends of ``scripts/differential`` give the records of ``tests/differential/golden.jsonl``.

``python scripts/differential record --pinned --out tests/differential/golden.jsonl`` writes the
golden again, for a change that changes output on purpose.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import scriptconv

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "differential"
GOLDEN = ROOT / "tests" / "differential" / "golden.jsonl"
SYMBOLS = GOLDEN.with_name("symbols.json")
# the subprocess reads the same tree as this test
TREE = Path(scriptconv.__file__).resolve().parent.parent


def _files():
    spec = importlib.util.spec_from_file_location("differential_files", SCRIPT / "files.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_pinned_backends_give_the_golden_records(tmp_path):
    files = _files()
    found_path = tmp_path / "records.jsonl"
    subprocess.run([sys.executable, str(SCRIPT), "record", "--pinned", "--tree", str(TREE),
                    "--out", str(found_path)], check=True)
    (golden_header, golden), (found_header, found) = files.read(GOLDEN), files.read(found_path)
    versions = (f"linguatag {found_header['linguatag']} is installed, the golden was recorded with "
                f"{golden_header['linguatag']}")
    one_side = sorted(golden.keys() ^ found.keys(), key=repr)
    assert not one_side, (
        f"{len(one_side)} keys are in the golden or the record only, first {one_side[0]}. A record is keyed "
        f"by its corpus line number, so a new corpus line goes at the end of the file. {versions}.")
    for key in sorted(golden, key=repr):
        assert golden[key] == found[key], (
            f"first differing record, {versions}:\n" + files.describe(key, golden[key], found[key]))


def test_the_symbols_file_holds_the_tables_of_the_tree(tmp_path):
    found_path = tmp_path / "symbols.json"
    run = subprocess.run([sys.executable, str(SCRIPT), "symbols", "--tree", str(TREE), "--out", str(found_path)],
                         capture_output=True, text=True, check=False)
    assert run.returncode == 0, run.stderr
    committed = json.loads(SYMBOLS.read_text(encoding="utf-8"))
    found = json.loads(found_path.read_text(encoding="utf-8"))
    changed = [f"{name}: added {sorted(set(found.get(name, [])) - set(committed.get(name, [])))}, "
               f"removed {sorted(set(committed.get(name, [])) - set(found.get(name, [])))}"
               for name in sorted(found.keys() | committed.keys()) if found.get(name) != committed.get(name)]
    assert not changed, (
        f"tests/differential/symbols.json is not current ({'; '.join(changed)}). Write it again with "
        "`python scripts/differential symbols --out tests/differential/symbols.json`, then record the golden "
        "again with `python scripts/differential record --pinned --out tests/differential/golden.jsonl`.")
