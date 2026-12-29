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

``model`` is the path of a word readings file: the readings of one voice or one
speaker. Its language reads with the stress settings and the words of the file,
and with no packaged data. The file is a JSON object::

    language    the language the readings are for
    stress      fields of the stress spec of the language to replace
    exceptions  {word: ipa}, read before the word list of the spec
    lexicon     {word: ipa}, the words of the engine
"""
import dataclasses
import hashlib
import json
import logging
import re
from typing import Dict, List, Optional, Tuple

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

    def __init__(self, packaged_lexicons: bool = True, model: Optional[str] = None):
        super().__init__(alphabet=Alphabet.IPA)
        self.packaged_lexicons = packaged_lexicons
        self.readings: Optional[dict] = None
        if model:
            with open(model, encoding="utf-8") as readings:
                self.readings = json.load(readings)
            if "language" not in self.readings:
                raise ValueError(f"{model}: a word readings file needs the key 'language'")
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

    def _reads_with_file(self, resolved_lang: str) -> bool:
        """Whether *resolved_lang* is the language of the readings file."""
        import orthography2ipa
        return bool(self.readings) and orthography2ipa.resolve(self.readings["language"]) == resolved_lang

    def _revision_distributions(self, lang: str) -> Tuple[str, ...]:
        return () if self._reads_with_file(lang) else self.revision_distributions

    def _engine_revision(self, lang: str) -> str:
        """The engine revision, with ``;o2i-readings==`` and a hash of the entries of the readings
        file for the language of that file. The hash does not cover the path or the layout of the file."""
        revision = super()._engine_revision(lang)
        if not self._reads_with_file(lang):
            return revision
        entries = json.dumps(self.readings, sort_keys=True, ensure_ascii=False).encode("utf-8")
        return f"{revision};o2i-readings=={hashlib.sha256(entries).hexdigest()[:12]}"

    def _spec_with_readings(self, resolved_lang: str):
        """The spec of *resolved_lang* with the exceptions and the stress fields of the readings file."""
        import orthography2ipa
        spec = orthography2ipa.get(resolved_lang)
        changes = {}
        if self.readings.get("exceptions"):
            changes["word_exceptions"] = {**(spec.word_exceptions or {}), **self.readings["exceptions"]}
        if self.readings.get("stress"):
            fields = {}
            for name, value in self.readings["stress"].items():
                old = getattr(spec.stress, name)
                # JSON has only lists; the spec holds tuples and sets
                fields[name] = type(old)(value) if isinstance(old, (tuple, set, frozenset)) else value
            changes["stress"] = dataclasses.replace(spec.stress, **fields)
        return dataclasses.replace(spec, **changes)

    def _engine(self, resolved_lang: str, lang: str, hooks=None):
        """The G2P engine of *resolved_lang* with the *hooks* (those of *lang* by default), built on first use."""
        if hooks is None:
            hooks = self.hooks(lang)
        key = (resolved_lang, lang) if hooks else (resolved_lang, None)
        if key not in self._cache:
            import orthography2ipa
            stages = {"expand": hooks.get("normalize"), "mark": hooks.get("diacritize")}
            if self._reads_with_file(resolved_lang):
                self._cache[key] = orthography2ipa.G2P(
                    resolved_lang, spec=self._spec_with_readings(resolved_lang),
                    pipeline=orthography2ipa.Pipeline(lexicon=self.readings.get("lexicon") or {}, **stages))
            else:
                lexicon, fragments = self._packaged(resolved_lang)
                self._cache[key] = orthography2ipa.G2P(
                    resolved_lang, pipeline=orthography2ipa.Pipeline(
                        lexicon=lexicon, fragments=fragments, **stages))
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
