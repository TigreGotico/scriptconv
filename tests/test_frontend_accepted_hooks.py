"""TextFrontend hands the stages that a backend accepts to the backend as callables."""
import pytest

pytest.importorskip("orthography2ipa")

from scriptconv.frontend import FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers.base import GraphemePhonemizer
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer


def digits_as_words(text, lang):
    return text.replace("5", "five")


def frontend(normalizer=None, diacritize=False, backend=None):
    return TextFrontend(FrontendConfig("en-US", normalizer=normalizer, stages=Stages(diacritize=diacritize)),
                        backend or Orthography2IPAPhonemizer(packaged_lexicons=False))


def test_the_o2i_backend_receives_the_hooks_bound_to_the_lang():
    seen = []

    def mark(text, lang, diacritizer_model=None):
        seen.append(lang)
        return text

    import scriptconv.frontend as module
    original, module.diacritize = module.diacritize, mark
    try:
        tf = frontend(digits_as_words, diacritize=True)
        assert set(tf.backend.hooks) == {"normalize", "diacritize"}
        assert tf.backend.hooks["normalize"](" 5 ") == " five "
        tf.phonemize("I have 5 cats.")
    finally:
        module.diacritize = original
    assert seen and set(seen) == {"en-US"}


def test_a_plain_run_is_expanded_by_the_engine():
    expected = frontend().phonemize("I have five cats.")
    assert frontend(digits_as_words).phonemize("I have 5 cats.") == expected


def test_a_phoneme_tag_stays_intact():
    """The frontend removes the punctuation of a tag, so the tag goes to the backend directly."""
    calls = []

    def spy(text):
        calls.append(text)
        return text.replace("5", "five")

    plain = Orthography2IPAPhonemizer(packaged_lexicons=False)
    hooked = plain.with_hooks({"normalize": spy})
    text = 'I have 5 <phoneme alphabet="ipa" ph="fajv">5</phoneme> cats'
    assert hooked.phonemize_string(text, "en-US") == plain.phonemize_string(
        'I have five <phoneme alphabet="ipa" ph="fajv">5</phoneme> cats', "en-US")
    assert calls and not any("fajv" in call for call in calls)


class Owner(GraphemePhonemizer):
    owned_stages = frozenset({"normalize"})


def test_an_owner_without_accepted_hooks_gets_no_hooks_and_no_normalisation():
    tf = TextFrontend(FrontendConfig("en-US", normalizer=digits_as_words), Owner(Alphabet.IPA))
    assert tf.backend.hooks == {}
    assert "5" in "".join(tf.phonemize("I have 5 cats.")[0])
