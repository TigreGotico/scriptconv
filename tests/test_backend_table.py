"""docs/backends.md holds one row per Phonemizer member, as scripts/backend_table.py writes it."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "backend_table.py"


def test_the_backend_table_matches_the_registry():
    result = subprocess.run([sys.executable, str(SCRIPT), "--check"],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_the_language_table_matches_the_registry(tmp_path):
    spec = importlib.util.spec_from_file_location("backend_table", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    text = (ROOT / "docs" / "languages.md").read_text(encoding="utf-8")
    assert "| `pt-PT` | `tugaphone` | `pt-phonemizers` | `Latn` |" in text
    page = tmp_path / "languages.md"
    page.write_text(text, encoding="utf-8")
    script.LANG_DOC = page

    assert script.main(["--check"]) == 0
    assert script.main(["--write"]) == 0
    assert page.read_text(encoding="utf-8") == text


@pytest.mark.parametrize("marker", ["<!-- backends:start -->", "<!-- backends:end -->"])
def test_write_refuses_a_page_without_a_marker(tmp_path, marker):
    spec = importlib.util.spec_from_file_location("backend_table", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    page = tmp_path / "backends.md"
    text = (ROOT / "docs" / "backends.md").read_text(encoding="utf-8").replace(marker, "")
    page.write_text(text, encoding="utf-8")
    script.DOC = page

    assert script.main(["--write"]) == 1
    assert page.read_text(encoding="utf-8") == text


LEADERS = ["pt-PT", "pt-BR", "es-CO", "fr-FR", "it-IT", "de-DE", "nl-NL", "da-DK", "kab", "hi-IN", "bn-IN", "mwr"]


def _language_rows():
    return {row.split("|")[1].strip(" `"): row.split("|")[2]
            for row in (ROOT / "docs" / "languages.md").read_text(encoding="utf-8").splitlines()
            if row.startswith("| `")}


def test_the_leader_languages_come_first_in_the_fixed_order():
    assert list(_language_rows())[:12] == LEADERS


def test_each_leader_row_names_the_backend_that_phonemizer_for_lang_returns():
    from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY, phonemizer_for_lang
    by_class = {cls: member for member, (_, cls, _) in PHONEMIZER_REGISTRY.items()}
    rows = _language_rows()
    for lang in LEADERS:
        member = by_class[type(phonemizer_for_lang(lang)).__name__]
        assert f"`{member.value}`" in rows[lang], (lang, rows[lang])
    assert "unsupported" in rows["mwr"]


def test_the_other_languages_follow_in_the_order_of_lang_defaults():
    from scriptconv.phonemizers.registry import LANG_DEFAULTS
    others = [lang for lang in LANG_DEFAULTS if lang not in {leader.split("-")[0] for leader in LEADERS}]
    rows = _language_rows()
    assert list(rows)[12:] == others
    for lang in others:
        assert rows[lang].strip(" `").split("`, `")[0] == LANG_DEFAULTS[lang][0].value


def test_each_backend_is_named_on_one_family_page(capsys):
    spec = importlib.util.spec_from_file_location("backend_table", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    from scriptconv.phonemizers.enums import Phonemizer

    assert script.check_families() == 0
    assert f"{len(Phonemizer)} backends in the enum, {len(Phonemizer)} rows on 5 family pages" in capsys.readouterr().out


def test_a_backend_missing_from_the_family_pages_fails_the_check(tmp_path, capsys):
    spec = importlib.util.spec_from_file_location("backend_table", SCRIPT)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    for name in script.FAMILIES:
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        (tmp_path / name).write_text("\n".join(row for row in text.splitlines() if not row.startswith("| `dizione`")),
                                     encoding="utf-8")
    script.DOC = tmp_path / "backends.md"

    assert script.check_families() == 1
    assert "missing ['dizione']" in capsys.readouterr().out
