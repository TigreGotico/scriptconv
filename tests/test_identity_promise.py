"""An equal revision with a different setting gives different symbols; equal settings give equal symbols."""
import pytest

from scriptconv.frontend import FrontendConfig, TextFrontend
from scriptconv.phonemizers import GraphemePhonemizer, Phonemizer, UnicodeCodepointPhonemizer

TEXT = "Ab-c (d); e"


@pytest.mark.parametrize("setting, text, lang, symbols", [
    ({}, TEXT, "en", "ab-c d, e"),
    ({"lowercase": False}, TEXT, "en", "Ab-c d, e"),
    ({"in_word_chars": ""}, TEXT, "en", "ab c d, e"),
    ({"drop_chars": ""}, TEXT, "en", "ab-c (d), e"),
    ({"replace_chars": {}}, TEXT, "en", "ab-c d; e"),
    ({"stress_notation": "plus"}, "приве́т", "ru", "прив+ет"),
    ({"stress_notation": "none"}, "приве́т", "ru", "привет"),
])
def test_a_setting_changes_the_symbols_and_not_the_revision(setting, text, lang, symbols):
    default = GraphemePhonemizer()
    changed = GraphemePhonemizer(**setting)
    assert changed.identity(lang).revision == default.identity(lang).revision
    assert changed.phonemize_string(text, lang) == symbols


def test_equal_settings_give_equal_symbols():
    first = GraphemePhonemizer(lowercase=False, in_word_chars="")
    second = GraphemePhonemizer(lowercase=False, in_word_chars="")
    assert first.identity("en").revision == second.identity("en").revision
    assert first.phonemize_string(TEXT, "en") == second.phonemize_string(TEXT, "en") == "Ab c d, e"


def test_keep_punctuation_is_part_of_the_frontend_revision():
    plain = TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES)).identity()
    kept = TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, keep_punctuation=True)).identity()
    assert kept.revision == plain.revision + ";keep_punctuation"


@pytest.mark.parametrize("form, codepoints", [("NFC", ["0xe9"]), ("NFD", ["0x65", "0x301"])])
def test_the_unicode_form_changes_the_symbols_and_not_the_revision(form, codepoints):
    default = UnicodeCodepointPhonemizer()
    changed = UnicodeCodepointPhonemizer(form=form)
    assert changed.identity("en").revision == default.identity("en").revision
    assert [hex(ord(c)) for c in changed.phonemize_string("é", "en")] == codepoints


@pytest.mark.parametrize("register, symbols", [("pausal", "kiˈtaːb ˈmadrasa"), ("full", "kiˈtaːbun mudˈrisata")])
def test_the_arbtok_register_changes_the_symbols_and_not_the_revision(register, symbols):
    arbtok = pytest.importorskip("scriptconv.phonemizers.ar", reason="arbtok is not installed")
    pytest.importorskip("arbtok", reason="arbtok is not installed")
    default = arbtok.ArbtokPhonemizer(register="pausal")
    changed = arbtok.ArbtokPhonemizer(register=register)
    assert changed.identity("ar").revision == default.identity("ar").revision
    assert changed.phonemize_string("كتاب مدرسة", "ar") == symbols


def test_dizione_overrides_change_the_symbols_and_the_revision():
    from scriptconv.phonemizers.dizione import DizionePhonemizer
    pytest.importorskip("numpy", reason="dizione needs numpy")
    default = DizionePhonemizer()
    taught = DizionePhonemizer(overrides={"kubernetes": "k ˌuː b ɚ n ˈɛ ɾ iː z"})
    assert default.phonemize_string("kubernetes", "en-US") == "kuːbɚnˈiːts"
    assert taught.phonemize_string("kubernetes", "en-US") == "kˌuːbɚnˈɛɾiːz"
    assert taught.identity("en-US").revision == default.identity("en-US").revision + ";dizione-overrides==2a98849635e5"
