"""``get_lang`` of the orthography2ipa backend separates an unknown spec from any other failure."""
import orthography2ipa
import pytest

from scriptconv.phonemizers import o2ipa
from scriptconv.phonemizers.base import UnsupportedLanguageError


@pytest.fixture
def unknown_spec(monkeypatch):
    """A resolved spec that the cache does not know, so ``get_lang`` builds its G2P."""
    monkeypatch.setattr(o2ipa, "_KNOWN_SPECS", set())


def test_a_failure_other_than_an_unknown_spec_is_not_an_unsupported_language(unknown_spec, monkeypatch):
    def broken(spec, *args, **kwargs):
        raise ValueError("corrupt lexicon")

    monkeypatch.setattr(orthography2ipa, "G2P", broken)
    with pytest.raises(ValueError, match="^corrupt lexicon$") as caught:
        o2ipa.Orthography2IPAPhonemizer.get_lang("pt-PT")
    assert not isinstance(caught.value, UnsupportedLanguageError)


def test_an_unknown_spec_is_an_unsupported_language(unknown_spec):
    with pytest.raises(UnsupportedLanguageError) as caught:
        o2ipa.Orthography2IPAPhonemizer.get_lang("xx-invalid-tag")
    assert str(caught.value) == "orthography2ipa: unsupported language 'xx-invalid-tag'"
