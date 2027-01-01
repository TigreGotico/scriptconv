"""What GruutPhonemizer gives for a clause with no readable word, and without language data."""
import sys
from unittest.mock import MagicMock, patch

import gruut.lang
import gruut_lang_en
import pytest

import scriptconv.phonemizers.mul as mul
from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.mul import GruutPhonemizer


@pytest.fixture(autouse=True)
def empty_cache():
    with patch.object(mul.gruut, "_GRUUT", mul._GruutProcessors()):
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
@pytest.mark.parametrize("lang", ["de", "ca"])
def test_missing_language_data_raises_the_install_hint(lang, text):
    with patch.object(gruut.lang, "find_lang_dir", return_value=None):
        with pytest.raises(RuntimeError, match=rf"did you install gruut\[{lang}\] \?"):
            GruutPhonemizer().phonemize_string(text, lang)
    assert mul.gruut._GRUUT.processors == {}


def test_missing_data_that_gruut_reports_with_a_key_error_raises_the_install_hint():
    fake = MagicMock()
    fake.TextProcessor.return_value.get_settings.side_effect = KeyError("lookup_phonemes")
    with patch.dict(sys.modules, {"gruut": fake}):
        with pytest.raises(RuntimeError, match=r"did you install gruut\[ca\] \?"):
            GruutPhonemizer().phonemize_string("bon dia", "ca")
    assert mul.gruut._GRUUT.processors == {}


@pytest.mark.parametrize("data, phonemes", [
    ("lexicon.db", "hɛlˈoʊ wˈɚld ."),
    ("g2p", "hˈɛloʊ wˈɚld ."),
])
def test_a_data_directory_with_only_one_source_reads_text(tmp_path, data, phonemes):
    (tmp_path / data).symlink_to(gruut_lang_en.get_lang_dir() / data)
    with patch.object(gruut.lang, "find_lang_dir", return_value=tmp_path):
        assert GruutPhonemizer().phonemize_string("Hello world.", "en-US") == phonemes


def test_the_first_clause_is_given_before_the_next_one_is_read():
    read = []

    class Recording(GruutPhonemizer):
        def phonemize_string(self, text, lang):
            read.append(text)
            return super().phonemize_string(text, lang)

    frontend = TextFrontend(FrontendConfig("en-US", Phonemizer.GRUUT, keep_punctuation=True), backend=Recording())
    chunks = frontend.phonemize_lazy("Hello, world.", Stages(chunk=Chunk.CLAUSE))
    assert "".join(next(chunks)).strip() == "hɛlˈoʊ,"
    assert read == ["Hello"]
    assert "".join(next(chunks)) == "wˈɚld."
    assert read == ["Hello", "world"]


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
