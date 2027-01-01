"""GruutPhonemizer keeps one processor for each language in the module cache `_GRUUT`."""
import sys
from unittest.mock import MagicMock, patch

import pytest

import scriptconv.phonemizers.mul as mul
from scriptconv.phonemizers.mul import GruutPhonemizer


def _sentence(text, words):
    sentence = MagicMock()
    sentence.text = text
    sentence.__iter__.side_effect = lambda: iter([MagicMock(phonemes=w) for w in words])
    sentence.__bool__.return_value = True
    return sentence


@pytest.fixture
def gruut():
    """A fake gruut whose TextProcessor counts its constructions; the cache starts empty."""
    processor = MagicMock(return_value=(MagicMock(), MagicMock()))
    processor.sentences.return_value = [_sentence("hi?", [["h", "aɪ"], ["‖"]])]
    processor.get_settings.return_value.lookup_phonemes = None
    fake = MagicMock()
    fake.TextProcessor.return_value = processor
    with patch.dict(sys.modules, {"gruut": fake}), patch.object(mul.gruut, "_GRUUT", mul._GruutProcessors()):
        yield fake


def test_a_second_call_reuses_the_loaded_processor(gruut):
    phonemizer = GruutPhonemizer()
    assert phonemizer.phonemize_string("hi?", "en") == "haɪ ?"
    assert phonemizer.phonemize_string("hi?", "en") == "haɪ ?"
    assert gruut.TextProcessor.call_count == 1
    assert list(mul.gruut._GRUUT.processors) == ["en"]


def test_a_replaced_cache_loads_a_fresh_processor(gruut):
    GruutPhonemizer().phonemize_string("hi?", "en")
    with patch.object(mul.gruut, "_GRUUT", mul._GruutProcessors()):
        GruutPhonemizer().phonemize_string("hi?", "en")
    assert gruut.TextProcessor.call_count == 2


def test_each_language_has_its_own_processor(gruut):
    phonemizer = GruutPhonemizer()
    phonemizer.phonemize_string("hi?", "en")
    phonemizer.phonemize_string("hi?", "fr")
    assert gruut.TextProcessor.call_count == 2
    assert sorted(mul.gruut._GRUUT.processors) == ["en", "fr"]


def test_the_cached_lookup_copies_its_pronunciations(gruut):
    original = object()
    gruut.TextProcessor.return_value.get_settings.return_value.lookup_phonemes = original
    GruutPhonemizer().phonemize_string("hi?", "en")
    lookup = gruut.TextProcessor.return_value.get_settings.return_value.lookup_phonemes
    assert type(lookup) is mul._CopyingLookup
    assert lookup.lookup is original


def test_an_empty_sentence_is_skipped(gruut):
    empty = MagicMock()
    empty.__iter__.side_effect = lambda: iter([])
    empty.__bool__.return_value = False
    empty.text = ""
    gruut.TextProcessor.return_value.sentences.return_value = [empty]
    assert list(GruutPhonemizer()._text_to_phonemes("...", "en")) == []
