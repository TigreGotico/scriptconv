"""``scriptconv.phonemizers.mul`` gives each of its names, public and private.

Consumers and tests import these names from ``mul``.
"""
import importlib

import pytest

from scriptconv.phonemizers import mul

# a name that mul imports -> the module that has the object
IMPORTED = {
    "json": None,
    "os": None,
    "shutil": None,
    "subprocess": None,
    "threading": None,
    "weakref": None,
    "Dict": "typing",
    "List": "typing",
    "Optional": "typing",
    "Sequence": "typing",
    "Tuple": "typing",
    "TYPE_CHECKING": "typing",
    "LanguageTag": "linguatag",
    "LanguageTagError": "linguatag",
    "parse_tag": "linguatag",
    "standardize_lang": "linguatag",
    "_diacritizer_family": "scriptconv.diacritics",
    "strip_diacritics": "scriptconv.diacritics",
    "Alphabet": "scriptconv.phonemizers.enums",
    "BasePhonemizer": "scriptconv.phonemizers.base",
    "UnsupportedLanguageError": "scriptconv.phonemizers.base",
    "require_engine": "scriptconv.phonemizers.base",
}

# the names that mul defines
OWN = ["ByT5Phonemizer", "CharsiuPhonemizer", "EpitranPhonemizer", "GoruutPhonemizer", "GruutPhonemizer",
       "PhonetisaurusPhonemizer", "ProviderSpec", "make_session", "_CopyingLookup", "_GRUUT",
       "_GruutProcessors", "_is_hk_cantonese", "_stop_goruut_server"]


@pytest.mark.parametrize("name,source", IMPORTED.items())
def test_mul_gives_the_imported_object(name, source):
    expected = importlib.import_module(name) if source is None else getattr(importlib.import_module(source), name)
    assert getattr(mul, name) is expected


@pytest.mark.parametrize("name", OWN)
def test_mul_gives_its_own_name(name):
    assert name in vars(mul)
