"""Names and arguments that a consumer reads: the default diacritizer model, the ARPAbet table argument and a warning-free import."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scriptconv.diacritics import DEFAULT_DIACRITIZER_MODEL
from scriptconv.notation import arpa_to_ipa

ROOT = Path(__file__).resolve().parent.parent


def test_the_default_diacritizer_model_is_public():
    assert DEFAULT_DIACRITIZER_MODEL == "rawi-ensemble"


@pytest.mark.parametrize("arpa, ipa", [
    ("HH AH0 L OW1", "həloʊ"),
    ("JH AH1 S T", "dʒʌst"),
    ("TH AE1 NG K S", "θæŋks"),
    ("ER0", "ɚ"),
    ("ER1 UNKNOWN", "ɝUNKNOWN"),
])
def test_the_default_table_is_unchanged(arpa, ipa):
    assert arpa_to_ipa(arpa) == ipa
    assert arpa_to_ipa(arpa, table=None) == ipa


def test_a_table_replaces_the_built_in_symbols():
    table = {"B": "b", "ER": "ɜ˞", "ER0": "ɚ", "ER1": "ɝ", "D": "d"}
    assert arpa_to_ipa("B ER1 D ER0", table=table) == "bɝdɚ"
    assert arpa_to_ipa("B ER2 D", table=table) == "bɜ˞d"
    assert arpa_to_ipa("B ER1 D", table={"B": "B", "ER": "E", "D": "D"}) == "BED"
    assert arpa_to_ipa("B ER1 D", table={"B": "B"}, errors="replace") == "B??"
    assert arpa_to_ipa("B ER1 D", table={"B": "B", "ER": "E", "D": "D"}, stress=True) == "BˈED"


def test_the_package_imports_without_a_warning():
    code = "import scriptconv, scriptconv.phonemizers.mul, scriptconv.frontend"
    result = subprocess.run([sys.executable, "-W", "error", "-c", code], capture_output=True, text=True,
                            env={**os.environ, "PYTHONPATH": str(ROOT)}, cwd=ROOT.parent)
    assert (result.returncode, result.stderr) == (0, "")
