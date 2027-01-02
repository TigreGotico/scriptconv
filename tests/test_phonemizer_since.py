"""Each Phonemizer member names the first release that holds it."""
import pytest
from packaging.version import Version

from scriptconv.version import VERSION_STR
from scriptconv.phonemizers import PHONEMIZER_SINCE, Phonemizer


def test_every_member_has_a_version():
    assert [m for m in Phonemizer if m not in PHONEMIZER_SINCE] == []
    assert [m for m in PHONEMIZER_SINCE if m not in Phonemizer] == []


def test_versions_are_pep440_and_not_ahead_of_the_package():
    current = Version(VERSION_STR)
    assert [m for m, v in PHONEMIZER_SINCE.items() if Version(v) > current] == []


@pytest.mark.parametrize("member, version", [
    (Phonemizer.UNICODE, "0.0.3a12"),
    (Phonemizer.VOSK, "0.0.4a10"),
    (Phonemizer.PAWP, "0.0.4a193"),
])
def test_spot_values_from_history(member, version):
    assert PHONEMIZER_SINCE[member] == version
