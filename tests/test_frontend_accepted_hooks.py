"""TextFrontend hands the stages that a backend accepts to the backend as callables."""
import unicodedata

import pytest

pytest.importorskip("orthography2ipa")

import scriptconv.frontend as frontend_module
from scriptconv.frontend import FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers.base import GraphemePhonemizer
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer


def digits_as_words(text, lang):
    return text.replace("5", "five")


def frontend(normalizer=None, diacritize=False, lang="en-US", strict=False):
    return TextFrontend(FrontendConfig(lang, normalizer=normalizer, strict=strict,
                                       stages=Stages(diacritize=diacritize)),
                        Orthography2IPAPhonemizer(packaged_lexicons=False))


def letters(text):
    return "".join(c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) != "Mn")


def test_the_o2i_backend_receives_the_hooks_bound_to_the_lang(monkeypatch):
    seen = []

    def mark(text, lang, diacritizer_model=None):
        seen.append(lang)
        return text

    monkeypatch.setattr(frontend_module, "diacritize", mark)
    tf = frontend(digits_as_words, diacritize=True)
    hooks = tf._reader(tf._resolve(None)).hooks("en-US")
    assert set(hooks) == {"normalize", "diacritize"}
    assert hooks["normalize"](" 5 ") == " five "
    tf.phonemize("I have 5 cats.")
    assert seen == ["en-US"]


def test_each_lang_gets_its_own_hooks():
    seen = []

    def spy(text, lang):
        seen.append(lang)
        return text

    tf = frontend(spy)
    tf.phonemize("I have cats.")
    tf.phonemize("Tenho gatos.", Stages(lang="pt-PT"))
    assert seen == ["en-US", "pt-PT"]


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
    hooked = plain.with_hooks(lambda lang: {"normalize": spy})
    text = 'I have 5 <phoneme alphabet="ipa" ph="fajv">5</phoneme> cats'
    assert hooked.phonemize_string(text, "en-US") == plain.phonemize_string(
        'I have five <phoneme alphabet="ipa" ph="fajv">5</phoneme> cats', "en-US")
    assert calls == ["I have 5 ", " cats"]


def test_a_diacritizer_that_changes_letters_gives_only_its_marks(monkeypatch):
    """Alif maqsura as ya and a dropped tatweel: the hook keeps the letters of the text."""
    def respell(text, lang, diacritizer_model=None):
        return text.replace("ى", "يَ").replace("ـ", "").replace("مصر", "مِصْر")

    monkeypatch.setattr(frontend_module, "diacritize", respell)
    tf = frontend(diacritize=True, lang="ar", strict=True)
    text = "على مـــصر"
    marked = tf._reader(tf._resolve(None)).hooks("ar")["diacritize"](text)
    assert letters(marked) == letters(text)
    assert "ِ" in marked and "ْ" in marked
    assert tf.phonemize(text + ".")


@pytest.mark.parametrize("text", ["أكل إبراهيم على مـــصر.", "ذهب الولد إلى المدرسة."])
def test_the_arabic_diacritizer_keeps_the_mark_contract(text):
    pytest.importorskip("text2tashkeel")
    tf = frontend(diacritize=True, lang="ar", strict=True)
    marked = tf._reader(tf._resolve(None)).hooks("ar")["diacritize"](text)
    assert letters(marked) == letters(text) and marked != text
    assert tf.phonemize(text)


def test_a_call_without_normalize_runs_no_normaliser():
    calls = []

    def two_as_word(text, lang):
        calls.append(text)
        return text.replace("2", "dois")

    tf = frontend(two_as_word, lang="pt-PT")
    tf.phonemize("tenho 2 gatos.", Stages(normalize=False))
    assert calls == []
    tf.phonemize("tenho 2 gatos.")
    assert calls == ["tenho 2 gatos."]


def test_a_call_without_diacritize_runs_no_diacritizer(monkeypatch):
    calls = []

    def mark(text, lang, diacritizer_model=None):
        calls.append(text)
        return text

    monkeypatch.setattr(frontend_module, "diacritize", mark)
    tf = frontend(diacritize=True)
    tf.phonemize("I have cats.", Stages(diacritize=False))
    assert calls == []
    tf.phonemize("I have cats.")
    assert calls == ["I have cats."]


def test_the_normaliser_hook_reads_the_punctuation():
    calls = []

    def spy(text, lang):
        calls.append(text)
        return text

    frontend(spy, lang="pt-PT").phonemize("O Dr. Silva tem 10%, ok.")
    assert "".join(calls) == "O Dr. Silva tem 10%, ok."


class Owner(GraphemePhonemizer):
    owned_stages = frozenset({"normalize"})


def test_an_owner_without_accepted_hooks_gets_no_hooks_and_no_normalisation():
    tf = TextFrontend(FrontendConfig("en-US", normalizer=digits_as_words), Owner(Alphabet.IPA))
    assert tf._reader(tf._resolve(None)).hooks("en-US") == {}
    assert "5" in "".join(tf.phonemize("I have 5 cats.")[0])
