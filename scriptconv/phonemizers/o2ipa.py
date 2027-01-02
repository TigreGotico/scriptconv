"""The orthography2ipa phonemizer: one backend for every orthography2ipa spec, always IPA.

For undiacritized Arabic use ``ArbtokPhonemizer``, and for the Basque dialects
``EuskaphonePhonemizer``; both build on the same engine.

With ``packaged_lexicons=True`` (the default) the engine of each language holds
the packaged lexicon (``o2i-lexicons``) for that language, when a package
serves it: the exceptions, and the patches when the package ships them. A
regional spec inherits the lexicon that orthography2ipa names for it. The engine
also holds the packaged fragments, which give the stress and the sounds of
stems. No other orthography2ipa engine in the process sees them. With
``packaged_lexicons=False`` the engine runs on the rules alone.
"""
import logging
import re
from typing import Dict, List, Tuple

from scriptconv.phonemizers.base import (
    BasePhonemizer,
    UnreadRun,
    UnsupportedLanguageError,
    letter_runs_outside,
    require_engine,
)
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.scripts import lang_to_script

LOG = logging.getLogger(__name__)

# Spec codes whose G2P engine builds. ``orthography2ipa.resolve`` echoes an
# unknown tag, so get_lang builds the engine once per code to prove the spec.
_KNOWN_SPECS: set[str] = set()

_DIGITS = re.compile(r"\d+")
# The Mirandese Convenção Ortográfica (1999, PDF p.21) writes an elision with the
# apostrophe (m'agasalhou, l'alma); texts also use these look-alikes for it.
_MWL_APOSTROPHES = str.maketrans({"\u00b4": "'", "\u2019": "'", "\u2018": "'"})


class Orthography2IPAPhonemizer(BasePhonemizer):
    """Any language that ``orthography2ipa.resolve`` maps to a spec, to IPA.

    The BCP-47 closest match lives in orthography2ipa, so this wrapper does not
    repeat it. The engine of each language is built on first use and kept.
    """

    engine_distribution = "orthography2ipa"
    revision_distributions = ("o2i-lexicons",)

    def __init__(self, packaged_lexicons: bool = True):
        super().__init__(alphabet=Alphabet.IPA)
        self.packaged_lexicons = packaged_lexicons
        self._cache: Dict[tuple, object] = {}

    accepted_hooks = frozenset({"normalize", "diacritize"})

    # The Mirandese specs get the clause mark, for a rule that reads a question.
    clause_mark_langs = frozenset({"mwl", "mwl-x-sendim", "mwl-x-ifanes"})

    def with_hooks(self, source):
        backend = super().with_hooks(source)
        backend._cache = {}
        return backend

    def _packaged(self, resolved_lang: str) -> Tuple[Dict[str, str], tuple]:
        """The packaged lexicon and fragments of *resolved_lang*, each empty when no package serves it."""
        import orthography2ipa
        if not self.packaged_lexicons:
            return {}, ()
        try:
            fragments = orthography2ipa.packaged_fragments(resolved_lang)
        except LookupError:
            fragments = ()
        for patches in (True, False):
            try:
                return orthography2ipa.packaged_lexicon(resolved_lang, patches=patches), fragments
            except LookupError:
                continue
        return {}, fragments

    def _engine(self, resolved_lang: str, lang: str, hooks=None):
        """The G2P engine of *resolved_lang* with the *hooks* (those of *lang* by default), built on first use."""
        if hooks is None:
            hooks = self.hooks(lang)
        key = (resolved_lang, lang) if hooks else (resolved_lang, None)
        if key not in self._cache:
            import orthography2ipa
            lexicon, fragments = self._packaged(resolved_lang)
            self._cache[key] = orthography2ipa.G2P(
                resolved_lang, pipeline=orthography2ipa.Pipeline(
                    lexicon=lexicon, fragments=fragments,
                    expand=hooks.get("normalize"), mark=hooks.get("diacritize")))
        return self._cache[key]

    @classmethod
    def supported_langs(cls) -> List[str]:
        """Every language code orthography2ipa ships a spec for."""
        import orthography2ipa
        return orthography2ipa.available_codes()

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        """*target_lang* as the orthography2ipa spec code that ``orthography2ipa.resolve`` gives.

        ``orthography2ipa.resolve`` does the BCP-47 closest match.

        Raises:
            ValueError: If orthography2ipa has no spec for *target_lang*.
        """
        orthography2ipa = require_engine("orthography2ipa", "Orthography2IPA", "o2i")
        resolved = orthography2ipa.resolve(target_lang)
        if resolved not in _KNOWN_SPECS:
            try:
                orthography2ipa.G2P(resolved)
            except KeyError as exc:
                raise UnsupportedLanguageError(
                    f"orthography2ipa: unsupported language {target_lang!r}"
                ) from exc
            _KNOWN_SPECS.add(resolved)
        return resolved

    def phonemize_string(self, text: str, lang: str) -> str:
        resolved = self.get_lang(lang)
        if resolved == "mwl":
            text = text.translate(_MWL_APOSTROPHES)
        return self._engine(resolved, lang).transcribe(text)

    def unread(self, text: str, lang: str) -> Tuple[UnreadRun, ...]:
        """The digit runs, and the runs of letters that the engine gives no symbol for.

        With a ``normalize`` hook the hook owns the digits, so none is reported.
        The script of the language only proposes letter runs: the engine reads each
        one alone, and a run is reported when it gives no symbol.
        """
        runs = [] if "normalize" in self.hooks(lang) else [
            UnreadRun(m.group(), m.start(), m.end(), "backend") for m in _DIGITS.finditer(text)]
        script = lang_to_script(lang)
        if script is not None and not (script == "Latn" and text.isascii()):
            engine = self._engine(self.get_lang(lang), lang, hooks={})
            candidates = letter_runs_outside(text, (script,))
            read = {word: engine.transcribe(word).strip() for word in {run.text for run in candidates}}
            runs += [run for run in candidates if not read[run.text]]
        return tuple(sorted(runs, key=lambda run: run.start))
