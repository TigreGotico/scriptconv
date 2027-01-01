"""The pinned backends of ``scripts/differential.py`` give the records of ``tests/differential/golden.jsonl``.

``python scripts/differential.py record --pinned --out tests/differential/golden.jsonl`` writes the
golden again, for a change that changes output on purpose.
"""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import scriptconv

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "differential.py"
GOLDEN = ROOT / "tests" / "differential" / "golden.jsonl"


def _script():
    spec = importlib.util.spec_from_file_location("differential", SCRIPT)
    module = sys.modules[spec.name] = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_pinned_backends_give_the_golden_records(tmp_path):
    differential = _script()
    found_path = tmp_path / "records.jsonl"
    # the subprocess reads the same tree as this test
    env = {**os.environ, "PYTHONPATH": str(Path(scriptconv.__file__).resolve().parent.parent)}
    subprocess.run([sys.executable, str(SCRIPT), "record", "--pinned", "--out", str(found_path)],
                   check=True, env=env)
    golden, found = differential.load(GOLDEN), differential.load(found_path)
    one_side = sorted(golden.keys() ^ found.keys(), key=repr)
    assert not one_side, f"{len(one_side)} keys are in the golden or the record only, first {one_side[0]}"
    for key in sorted(golden, key=repr):
        assert golden[key] == found[key], "first differing record:\n" + differential.describe(
            key, golden[key], found[key])
