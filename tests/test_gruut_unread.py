"""What GruutPhonemizer gives for a clause with no readable word, and without language data."""
import sys
from unittest.mock import MagicMock, patch

import gruut.lang
import pytest

import scriptconv.phonemizers.mul as mul
from scriptconv.frontend import FrontendConfig, TextFrontend
from scriptconv.phonemizers.base import UnreadTextError
from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.mul import GruutPhonemizer


@pytest.fixture(autouse=True)
def empty_cache():
    with patch.object(mul, "_GRUUT", mul._GruutProcessors()):
        yield


def _clause_by_clause(text):
    phonemizer = GruutPhonemizer()
    phonemizer.keep_punctuation = True
    return "".join(phonemizer.phonemize_to_list(text, "en-US"))


@pytest.mark.parametrize("text, phonemes", [
    ("Hello, 你好, bye.", "hɛlˈoʊ, bˈaɪ."),
    ("The Greek letters α, β, and γ are used.", "ðə ɡɹˈik lˈɛtɚz, ˈænd ˈɑɹ jˈust."),
    ("Tokyo: 東京, Japan.", "tˈoʊkioʊ: d͡ʒəpˈæn."),
    ("5°, ok", "ˌoʊkˈeɪ"),
])
def test_an_unreadable_clause_is_left_out(text, phonemes):
    assert _clause_by_clause(text) == phonemes


def test_a_text_with_no_readable_word_gives_no_phonemes():
    assert GruutPhonemizer().phonemize_string("Ωμέγα", "en-US") == ""
    assert _clause_by_clause("Ωμέγα") == ""


def test_a_sentence_of_unreadable_words_keeps_its_full_stop():
    assert GruutPhonemizer().phonemize_string("Ωμέγα.", "en-US") == "."


@pytest.mark.parametrize("text", ["hello", "hallo welt."])
def test_missing_language_data_raises_the_install_hint(text):
    with patch.object(gruut.lang, "find_lang_dir", return_value=None):
        with pytest.raises(RuntimeError, match=r"did you install gruut\[de\] \?"):
            GruutPhonemizer().phonemize_string(text, "de")
    assert mul._GRUUT.processors == {}


def _frontend(strict):
    return TextFrontend(FrontendConfig("en-US", Phonemizer.GRUUT, keep_punctuation=True, strict=strict))


def test_the_frontend_reads_the_rest_and_reports_the_run():
    segments = list(_frontend(strict=False).segments("Hello, 你好, bye."))
    assert "".join(p for segment in segments for p in segment.phonemes) == "hɛlˈoʊ, bˈaɪ."
    assert [run.text for segment in segments for run in segment.unread] == ["你好"]


def test_the_strict_frontend_raises_with_the_unread_run():
    with pytest.raises(UnreadTextError) as error:
        _frontend(strict=True).phonemize("Hello, 你好, bye.")
    assert error.value.unread == ("你好",)


def test_a_foreign_run_that_gruut_reads_is_not_reported():
    assert [run.text for run in GruutPhonemizer().unread("hello, 東京", "en-US")] == ["東京"]
    assert GruutPhonemizer().unread("Ωμέγα", "ru") == ()


@pytest.mark.parametrize("text, sentences, phonemes", [
    ("wow!", [("wow!", [["w", "aʊ"], ["‖"]])], "waʊ !"),
    ("done", [("done", [["d", "ʌ", "n"], ["‖"]])], "dʌn ."),
    ("hi? wow!", [("hi?", [["h", "aɪ"], ["‖"]]), ("wow!", [["w", "aʊ"], ["‖"]])], "haɪ ? waʊ !"),
    ("hello", [("hello", [[]])], ""),
    ("", [], ""),
])
def test_punctuation_rules(text, sentences, phonemes):
    processor = MagicMock(return_value=(MagicMock(), MagicMock()))
    found = []
    for spelled, words in sentences:
        sentence = MagicMock(text=spelled)
        sentence.__iter__.return_value = [MagicMock(phonemes=w) for w in words]
        found.append(sentence)
    processor.sentences.return_value = found
    processor.get_settings.return_value.lookup_phonemes = None
    fake = MagicMock()
    fake.TextProcessor.return_value = processor
    with patch.dict(sys.modules, {"gruut": fake}):
        assert GruutPhonemizer().phonemize_string(text, "en") == phonemes
