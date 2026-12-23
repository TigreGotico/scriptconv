"""Dutch text reads a run of capital letters by the names of the letters.

The letter names are on the Dutch page of text2spoken, docs/languages/nl.md.
"""
from functools import partial

import pytest

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend, spoken_normalizer
from scriptconv.phonemizers.base import GraphemePhonemizer
from scriptconv.phonemizers.enums import Alphabet
from text2spoken import normalize


def frontend(lang, **config):
    config.setdefault("normalizer", spoken_normalizer())
    return TextFrontend(FrontendConfig(lang, **config), GraphemePhonemizer(Alphabet.IPA))


@pytest.mark.parametrize("lang", ["nl", "nl-NL", "nl-BE", "NL_nl", "nld"])
def test_dutch_reads_initialisms_by_letter_names(lang):
    assert frontend(lang).prepare("Ik reis met NS en KLM.") == "Ik reis met en es en kaa el em."


def test_a_sentence_in_capitals_keeps_its_words():
    """The rule for a shouted sentence needs the whole sentence, so the hook must not get single words."""
    text = "DE TREIN RIJDT NIET."
    assert frontend("nl-NL").prepare(text) == text


@pytest.mark.parametrize("chunk", list(Chunk))
def test_each_chunk_size_reads_the_same_letters(chunk):
    text = "De VRT en de NMBS, zegt men. DE TREIN RIJDT NIET."
    read = "".join(p for part in frontend("nl-BE").phonemize(text, Stages(chunk=chunk)) for p in part)
    assert read.replace(" ", "").startswith("deveeerteeendeenembeees")
    assert read.replace(" ", "").rstrip(".").endswith("detreinrijdtniet")


def test_the_language_of_the_call_decides():
    assert frontend("en-US").prepare("NS", Stages(lang="nl-NL")) == "en es"
    assert frontend("nl-NL").prepare("The BBC said so.", Stages(lang="en-US")) == "The BBC said so."


@pytest.mark.parametrize("lang", ["en-US", "de-DE", "pt-PT", "nds"])
def test_other_languages_keep_the_capitals(lang):
    assert "KLM" in frontend(lang).prepare("KLM")


def test_the_say_as_reads_with_the_letter_names():
    assert frontend("nl-NL").say_as("NS", "characters") == "en es"


def test_an_engine_that_spells_by_itself_gets_the_capitals():
    class Speller(GraphemePhonemizer):
        spells_initialisms = True

    text = "Ik reis met NS en KLM."
    assert TextFrontend(FrontendConfig("nl-NL", normalizer=spoken_normalizer()), Speller(Alphabet.IPA)).prepare(text) == text


def test_another_hook_gets_no_params():
    text = "Ik reis met NS."
    assert frontend("nl-NL", normalizer=partial(normalize)).prepare(text) == text
