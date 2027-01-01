"""``scriptconv.phonemizers.mul`` gives each name that its engine modules define.

Consumers and tests import these names from ``mul``.
"""
import ast
import importlib
import types
from pathlib import Path

import pytest

from scriptconv.phonemizers import mul

# a module of mul -> the names that it defines; a name that a module imports is not a name of the package
DEFINED = {
    "byt5": ["ByT5Phonemizer"],
    "cantonese": ["_is_hk_cantonese"],
    "charsiu": ["CharsiuPhonemizer"],
    "epitran": ["EpitranPhonemizer"],
    "goruut": ["GoruutPhonemizer", "_stop_goruut_server"],
    "gruut": ["GruutPhonemizer", "_CopyingLookup", "_GRUUT", "_GruutProcessors"],
    "phonetisaurus": ["PhonetisaurusPhonemizer"],
    "session": ["ProviderSpec", "make_session"],
}
NAMES = [(module, name) for module, names in DEFINED.items() for name in names]


@pytest.mark.parametrize("module,name", NAMES)
def test_mul_gives_the_object_of_the_module(module, name):
    source = importlib.import_module(f"scriptconv.phonemizers.mul.{module}")
    assert getattr(mul, name) is getattr(source, name)


def test_the_only_modules_of_mul_are_its_submodules():
    modules = {name: value.__name__ for name in dir(mul)
               if isinstance(value := getattr(mul, name), types.ModuleType) and name != "__builtins__"}
    assert modules == {name: f"scriptconv.phonemizers.mul.{name}" for name in DEFINED}


# a package with py.typed re-exports a name for a type checker only in the ``name as name`` form
EXPLICIT = {alias.name for node in ast.parse(Path(mul.__file__).read_bytes()).body
            if isinstance(node, ast.ImportFrom) for alias in node.names if alias.asname == alias.name}


@pytest.mark.parametrize("name", [name for _, name in NAMES])
def test_mul_re_exports_the_name_explicitly(name):
    assert name in EXPLICIT
