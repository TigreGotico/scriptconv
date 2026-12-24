"""The tables of docs/performance.md equal the numbers of benchmarks/results/frontend.json."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "bench_frontend.py"


def _script():
    spec = importlib.util.spec_from_file_location("bench_frontend", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def test_the_performance_tables_match_the_result_file():
    assert _script().main(["--check"]) == 0


def test_each_length_row_holds_the_time_of_the_result_file(capsys):
    script = _script()
    result = json.loads(script.RESULT.read_text(encoding="utf-8"))
    page = script.PAGE.read_text(encoding="utf-8")
    for name, rows in result["length"].items():
        for row in rows:
            assert script.fmt(row["ms"]) in page, (name, row)


def test_a_changed_cell_fails_the_check(tmp_path, capsys):
    script = _script()
    page = tmp_path / "performance.md"
    text = script.PAGE.read_text(encoding="utf-8")
    first = json.loads(script.RESULT.read_text(encoding="utf-8"))["length"]["dizione"][1]
    page.write_text(text.replace(script.fmt(first["ms"]), "1 ms", 1), encoding="utf-8")
    script.PAGE = page

    assert script.main(["--check"]) == 1
    assert "differs from frontend.json" in capsys.readouterr().out
