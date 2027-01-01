"""Text to IPA with gruut."""

import threading
from typing import Optional, Tuple

from scriptconv.phonemizers.base import BasePhonemizer, require_engine
from scriptconv.phonemizers.enums import Alphabet


class _GruutProcessors(threading.local):
    """The gruut processors of this thread, by language.

    gruut's lexicon is a sqlite connection, which only its own thread can use.
    gruut reads every sentence after the first, and the part-of-speech tags,
    with ``default_lang``, so each language needs its own processor.
    """

    def __init__(self):
        self.processors = {}


_GRUUT = _GruutProcessors()


class _CopyingLookup:
    """Gives each gruut word its own copy of the lexicon pronunciation.

    gruut caches each lexicon pronunciation as one list and gives that list to
    every word that reads it. The French liaison, which Italian also runs, the
    Catalan fusion, elision and diphthong rules, and the Farsi genitive rule
    change the list of the word in place. Without a copy, one "nous allons"
    adds the liaison z to every later "nous" in the process.
    """

    def __init__(self, lookup):
        self.lookup = lookup

    def __call__(self, *args, **kwargs):
        phonemes = self.lookup(*args, **kwargs)
        return None if phonemes is None else list(phonemes)


class GruutPhonemizer(BasePhonemizer):
    """Text to IPA with gruut, which splits the text into sentences itself."""

    engine_distribution = "gruut"
    GRUUT_LANGS = ["en", "ar", "ca", "cs", "de", "es", "fa", "fr", "it",
                   "lb", "nl", "pt", "ru", "sv", "sw"]
    SUPPORTED_LANGS = GRUUT_LANGS

    def __init__(self):
        super().__init__(Alphabet.IPA)

    def _revision_distributions(self, lang: str) -> Tuple[str, ...]:
        """The language pack of *lang*, ``gruut-lang-fr`` for ``fr``."""
        return (f"gruut-lang-{lang}",)

    def _text_to_phonemes(self, text: str, lang: Optional[str] = None):
        """The word phonemes of each sentence of *text*, one list per sentence."""
        lang = self.get_lang(lang)
        TextProcessor = require_engine("gruut", "Gruut", "gruut").TextProcessor
        processors = _GRUUT.processors
        processor = processors.get(lang)
        if processor is None:
            # Cache the processor only once its lookup copies: a processor
            # stored before a failed get_settings would leak on the next call.
            processor = TextProcessor(default_lang=lang)
            hint = f"did you install gruut[{lang}] ?"
            try:
                settings = processor.get_settings(lang)
            except KeyError as error:  # gruut's Catalan settings fail this way without a lexicon
                raise RuntimeError(hint) from error
            # gruut leaves both unset when it finds no language data
            if settings.lookup_phonemes is None and settings.guess_phonemes is None:
                raise RuntimeError(hint)
            if settings.lookup_phonemes is not None:
                settings.lookup_phonemes = _CopyingLookup(settings.lookup_phonemes)
            processors[lang] = processor
        graph, root = processor(text, lang=lang)
        for sentence in processor.sentences(graph, root):
            sent_phonemes = [w.phonemes for w in sentence if w.phonemes]
            if not sent_phonemes:
                continue
            if sentence.text.endswith("?"):
                sent_phonemes[-1] = ["?"]
            elif sentence.text.endswith("!"):
                sent_phonemes[-1] = ["!"]
            elif sentence.text.endswith(".") or sent_phonemes[-1] == ["‖"]:
                sent_phonemes[-1] = ["."]
            yield sent_phonemes

    def phonemize_string(self, text: str, lang: str) -> str:
        return " ".join(" ".join("".join(w) for w in sent_phonemes)
                        for sent_phonemes in self._text_to_phonemes(text, lang)).strip()
