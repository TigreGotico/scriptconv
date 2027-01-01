"""scriptconv/phonemizers/registry.py holds one row for each Phonemizer member."""
from scriptconv.phonemizers import Phonemizer
from scriptconv.phonemizers.registry import _BACKENDS


def test_the_enum_and_the_rows_have_the_same_members():
    assert sorted(row.member.value for row in _BACKENDS) == sorted(member.value for member in Phonemizer)
