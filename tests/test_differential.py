"""The pinned backends of ``scripts/differential`` give the records of ``tests/differential/golden.jsonl``.

``python scripts/differential record --pinned --out tests/differential/golden.jsonl`` writes the
golden again, for a change that changes output on purpose.
"""
import importlib.util
import subprocess
import sys
from pathlib import Path

import scriptconv

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "differential"
GOLDEN = ROOT / "tests" / "differential" / "golden.jsonl"


def _files():
    spec = importlib.util.spec_from_file_location("differential_files", SCRIPT / "files.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_pinned_backends_give_the_golden_records(tmp_path):
    files = _files()
    found_path = tmp_path / "records.jsonl"
    # the subprocess reads the same tree as this test
    tree = Path(scriptconv.__file__).resolve().parent.parent
    subprocess.run([sys.executable, str(SCRIPT), "record", "--pinned", "--tree", str(tree),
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
