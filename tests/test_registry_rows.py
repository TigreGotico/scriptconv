"""scriptconv/phonemizers/registry.py holds one row for each Phonemizer member."""
import tomllib
from pathlib import Path

import scriptconv.phonemizers
from scriptconv.phonemizers import Phonemizer, enums, registry
from scriptconv.phonemizers.registry import _BACKENDS

PYPROJECT = Path(__file__).resolve().parent.parent / "pyproject.toml"


def test_the_enum_and_the_rows_have_the_same_members():
    assert sorted(row.member.value for row in _BACKENDS) == sorted(member.value for member in Phonemizer)


def test_enums_and_the_package_give_the_first_releases_of_the_registry():
    assert enums.PHONEMIZER_SINCE is registry.PHONEMIZER_SINCE
    assert scriptconv.phonemizers.PHONEMIZER_SINCE is registry.PHONEMIZER_SINCE


def test_each_extra_of_a_row_is_an_extra_of_the_package():
    extras = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))["project"]["optional-dependencies"]
    assert {row.extra for row in _BACKENDS if row.extra} - set(extras) == set()
