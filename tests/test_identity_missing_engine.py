"""identity() of a backend whose engine is not installed raises the ImportError of phonemize()."""
import importlib.util

import pytest

from scriptconv.phonemizers import Phonemizer, get_phonemizer

# (backend, language, engine module): the engines load on the first call, not in the constructor
LAZY = [(Phonemizer.GRUUT, "en-US", "gruut"), (Phonemizer.JIEBA, "zh", "jieba"),
        (Phonemizer.ARBTOK, "ar", "arbtok"), (Phonemizer.EUSKAPHONE, "eu", "euskaphone"),
        (Phonemizer.ORTHOGRAPHY2IPA, "en-US", "orthography2ipa")]


@pytest.mark.parametrize("member, lang, module", LAZY)
def test_identity_raises_the_engine_import_error(member, lang, module):
    if importlib.util.find_spec(module):
        pytest.skip(f"{module} is installed")
    backend = get_phonemizer(member)
    with pytest.raises(ImportError) as phonemize_error:
        backend.phonemize_string("x", lang)
    with pytest.raises(ImportError) as identity_error:
        backend.identity(lang)
    assert str(identity_error.value) == str(phonemize_error.value)
    assert f"pip install {module}" in str(identity_error.value)


def test_identity_of_an_eager_backend_names_the_extra():
    if importlib.util.find_spec("misaki"):
        pytest.skip("misaki is installed")
    with pytest.raises(ImportError, match=r"scriptconv\[misaki\]"):
        get_phonemizer(Phonemizer.MISAKI).identity("en-US")
