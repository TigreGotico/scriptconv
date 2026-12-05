"""Backend language lists and the engine import message.

The expected values are literals.
"""
import pytest

from scriptconv.phonemizers.base import (
    BasePhonemizer,
    MissingLanguageError,
    UnsupportedLanguageError,
    require_engine,
)
from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.registry import get_phonemizer_class

# member -> (SUPPORTED_LANGS, [(tag, get_lang result or exception class, message)])
BACKENDS = {
    Phonemizer.MATOUB_KAB: (["kab"], [
        ("kab", "kab", None),
        ("pt-PT", UnsupportedLanguageError, "unsupported language code: pt-PT"),
        ("und", MissingLanguageError, "no language provided to phonemize: 'und'"),
    ]),
    Phonemizer.PHONIKUD: (["he"], [
        ("he", "he", None),
        ("ar", UnsupportedLanguageError, "unsupported language code: ar"),
        ("en", UnsupportedLanguageError, "unsupported language code: en"),
    ]),
    Phonemizer.JIEBA: (["zh"], [
        ("zh", "zh", None),
        ("zh-Hant-TW", UnsupportedLanguageError, "unsupported language code: zh-Hant-TW"),
        ("yue", UnsupportedLanguageError, "unsupported language code: yue"),
    ]),
    Phonemizer.GRUUT: (["en", "ar", "ca", "cs", "de", "es", "fa", "fr", "it",
                        "lb", "nl", "pt", "ru", "sv", "sw"], [
        ("pt-BR", "pt", None),
        ("en-GB", "en", None),
        ("de-DE", "de", None),
    ]),
    Phonemizer.MIRANDESE: (["mwl", "mwl-x-sendim", "mwl-x-ifanes"], [
        ("mwl", "mwl", None),
        ("pt-PT", UnsupportedLanguageError, "unsupported language code: pt-PT"),
        ("xx-invalid-tag", UnsupportedLanguageError, "unsupported language code: xx-invalid-tag"),
    ]),
    Phonemizer.G2PEN: (["en"], [
        ("en-US", "en", None),
        ("en", "en", None),
        ("pt-BR", UnsupportedLanguageError, "unsupported language code: pt-BR"),
    ]),
}


@pytest.mark.parametrize("member", list(BACKENDS), ids=lambda m: m.value)
def test_supported_langs_and_get_lang(member):
    languages, cells = BACKENDS[member]
    cls = get_phonemizer_class(member)
    assert list(cls.SUPPORTED_LANGS) == languages
    for tag, expected, message in cells:
        if isinstance(expected, str):
            assert cls.get_lang(tag) == expected
        else:
            with pytest.raises(expected) as caught:
                cls.get_lang(tag)
            assert type(caught.value) is expected
            assert str(caught.value) == message


def test_a_backend_with_no_languages_keeps_the_tag():
    assert BasePhonemizer.SUPPORTED_LANGS is None
    assert BasePhonemizer.get_lang("pt-PT") == "pt-PT"


def test_require_engine_names_the_package_the_label_and_the_extra():
    with pytest.raises(ImportError) as caught:
        require_engine("no_such_engine.sub", "Demo", "demo-extra")
    assert str(caught.value) == (
        "no_such_engine is required for the Demo phonemizer. "
        "Install it with 'pip install no_such_engine' "
        "(or 'pip install scriptconv[demo-extra]')."
    )
    assert isinstance(caught.value.__cause__, ImportError)


def test_require_engine_names_the_given_package():
    with pytest.raises(ImportError, match="^g2p_en is required for the Demo phonemizer"):
        require_engine("no_such_engine", "Demo", "demo-extra", package="g2p_en")
