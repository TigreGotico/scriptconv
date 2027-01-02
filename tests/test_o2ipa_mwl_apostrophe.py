import pytest

pytest.importorskip("orthography2ipa")

from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer


class _Echo:
    def transcribe(self, text):
        return text


@pytest.mark.parametrize("mark", ["´", "’", "‘"])
def test_mirandese_engine_gets_the_plain_apostrophe(mark, monkeypatch):
    phonemizer = Orthography2IPAPhonemizer(packaged_lexicons=False)
    monkeypatch.setattr(phonemizer, "_engine", lambda *args, **kwargs: _Echo())
    assert phonemizer.phonemize_string(f"m{mark}habies l{mark}uolmo", "mwl") == "m'habies l'uolmo"


def test_other_languages_keep_the_typographic_apostrophe(monkeypatch):
    phonemizer = Orthography2IPAPhonemizer(packaged_lexicons=False)
    monkeypatch.setattr(phonemizer, "_engine", lambda *args, **kwargs: _Echo())
    assert phonemizer.phonemize_string("d’água", "pt") == "d’água"
