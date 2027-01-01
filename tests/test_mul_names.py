"""``scriptconv.phonemizers.mul`` gives each of its names, public and private.

Consumers and tests import these names from ``mul``.
"""
import ast
import importlib
from pathlib import Path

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

# a module of mul -> the names that it defines
OWN = {
    "byt5": ["ByT5Phonemizer"],
    "cantonese": ["_is_hk_cantonese"],
    "charsiu": ["CharsiuPhonemizer"],
    "epitran": ["EpitranPhonemizer"],
    "goruut": ["GoruutPhonemizer", "_stop_goruut_server"],
    "gruut": ["GruutPhonemizer", "_CopyingLookup", "_GRUUT", "_GruutProcessors"],
    "phonetisaurus": ["PhonetisaurusPhonemizer"],
    "session": ["ProviderSpec", "make_session"],
}


@pytest.mark.parametrize("name,source", IMPORTED.items())
def test_mul_gives_the_imported_object(name, source):
    expected = importlib.import_module(name) if source is None else getattr(importlib.import_module(source), name)
    assert getattr(mul, name) is expected


@pytest.mark.parametrize("module,name", [(module, name) for module, names in OWN.items() for name in names])
def test_mul_gives_the_object_of_the_module(module, name):
    source = importlib.import_module(f"scriptconv.phonemizers.mul.{module}")
    assert getattr(mul, name) is getattr(source, name)


# a package with py.typed re-exports a name for a type checker only in the ``name as name`` form
EXPLICIT = {alias.name for node in ast.parse(Path(mul.__file__).read_bytes()).body
            if isinstance(node, (ast.Import, ast.ImportFrom)) for alias in node.names if alias.asname == alias.name}


@pytest.mark.parametrize("name", [*IMPORTED, *(name for names in OWN.values() for name in names)])
def test_mul_re_exports_the_name_explicitly(name):
    assert name in EXPLICIT
