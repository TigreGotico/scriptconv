"""Text to phonemes with a trained Phonetisaurus model."""

import os
from typing import Dict, List, Optional

from scriptconv.phonemizers.base import BasePhonemizer, require_engine
from scriptconv.phonemizers.enums import Alphabet


class PhonetisaurusPhonemizer(BasePhonemizer):
    """WFST grapheme-to-phoneme through the ``phonetisaurus`` bindings.

    https://github.com/AdolfVonKleist/Phonetisaurus

    All the knowledge of Phonetisaurus is in one trained FST, so the language
    and the symbol set belong to the model, not to this wrapper:

    * ``model`` is required. scriptconv never downloads a model;
      ``MODEL_SOURCES`` names where published models live.
    * The caller declares ``alphabet``, because the FST does not tell what it
      emits: a CMUdict model emits ARPA, an o2i or espeak model emits IPA.
    * There is no language check and no ``LANG_DEFAULTS`` entry.

    ``phonetisaurus`` ships the binaries that ``predict`` runs and the shared
    objects they link against, so applying a model needs no system package.
    """

    engine_distribution = "phonetisaurus"

    #: Where published FSTs come from. Documentation, never a download.
    MODEL_SOURCES = {
        "rhasspy": "https://github.com/rhasspy/*-g2p (one g2p.fst per language)",
        "cmudict": "trained from CMUdict with 'phonetisaurus train' (ARPA symbols)",
    }

    #: Symbol sets a Phonetisaurus model is known to be trained on. The wrapper
    #: passes the model's symbols through untouched, so this list says which
    #: declarations are meaningful, not which conversions happen.
    SUPPORTED_ALPHABETS = [Alphabet.IPA, Alphabet.ARPA, Alphabet.SAMPA,
                           Alphabet.XSAMPA, Alphabet.GRAPHEMES]

    def __init__(self, model: Optional[str] = None,
                 alphabet: Alphabet = Alphabet.IPA,
                 nbest: int = 1,
                 separator: str = " ",
                 normalizer=None):
        """
        Args:
            model: path to a trained Phonetisaurus FST. Required.
            alphabet: the symbol set the model emits.
            nbest: how many pronunciations the engine ranks per word. The best
                one is returned whatever this is.
            separator: joins the symbols of one word; pass "" for a bare string.
            normalizer: see :class:`BasePhonemizer`.
        """
        super().__init__(alphabet, normalizer=normalizer)
        phonetisaurus = require_engine("phonetisaurus", "Phonetisaurus", "phonetisaurus")
        if not model or not os.path.isfile(model):
            raise ValueError(
                "Phonetisaurus phonemization needs a local trained FST: pass "
                "model=<path> (scriptconv never downloads — see "
                "MODEL_SOURCES for where published models live)")
        self.phonetisaurus = phonetisaurus
        self.model = model
        self.nbest = nbest
        self.separator = separator

    def phonemize_string(self, text: str, lang: str) -> str:
        """The symbols of each word of *text*. *lang* is not used: the model decides the language."""
        words = text.split()
        if not words:
            return ""
        # predict() may reorder or drop a word, so the result is indexed by
        # word. With nbest > 1 it yields one pair per ranked pronunciation,
        # best first: keep the first pair of each word.
        guesses: Dict[str, List[str]] = {}
        for word, symbols in self.phonetisaurus.predict(
                words, self.model, nbest=self.nbest):
            guesses.setdefault(word, symbols)
        return " ".join(self.separator.join(guesses[w])
                        for w in words if w in guesses)
