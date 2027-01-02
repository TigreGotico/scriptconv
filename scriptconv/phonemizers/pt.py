import logging

from linguatag import standardize_lang

from scriptconv.phonemizers.base import BasePhonemizer, require_engine
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer

LOG = logging.getLogger(__name__)


class TugaphonePhonemizer(BasePhonemizer):
    owned_stages = frozenset({"normalize", "diacritize"})
    engine_distribution = "tugaphone"

    contact = "none"
    """The embedded-language policy that this backend passes to tugaphone."""

    def __init__(self):
        self.tuga = require_engine("tugaphone", "Tugaphone", "pt-phonemizers").TugaPhonemizer()
        super().__init__(Alphabet.IPA)

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        """The lect of *target_lang*: a tugaphone lect as tugaphone spells it, else the closest country lect.

        A lect that tugaphone lists, as ``pt-PT-x-porto``, passes through, so it
        keeps its own output. Any other tag goes through :meth:`match_lang`,
        because ``tugaphone.resolve_lect`` reads an unknown tag as ``pt-PT``.

        Raises:
            ValueError: If the language code is unsupported.
        """
        import tugaphone
        dialects = {standardize_lang(d): d for d in tugaphone.list_dialects()}
        if target_lang and (tag := standardize_lang(target_lang)) in dialects:
            return dialects[tag]
        return cls.match_lang(target_lang, ["pt-PT", "pt-BR", "pt-AO", "pt-MZ", "pt-TL"])

    def phonemize_string(self, text: str, lang: str) -> str:
        lang = self.get_lang(lang)
        return self.tuga.phonemize_sentence(text, lang, contact=self.contact)

    def continues_sentence(self, before: str, after: str, lang: str) -> bool:
        """True where the full stop of an abbreviation is not a sentence end to tugaphone.

        tugaphone expands an abbreviation by the words around it: ``apto. 31``
        reads "apartamento 31", and ``apto.`` alone stays as written. The cut
        is undone in three cases: tugaphone reads other words when the two
        sentences are one text; a lower-case word follows an abbreviation
        that tugaphone expands (``depto. de vendas``); a number follows such
        an abbreviation in lower case, or alone in its sentence (``pág. 12``).
        A capital after an expanded abbreviation starts a sentence
        (``Ltda. Fechou ontem.``).
        """
        from tugaphone.text_normalization import expand_abbreviations
        if not before.rstrip().endswith("."):
            return False
        lang = self.get_lang(lang)
        written = before.split()
        read_before = expand_abbreviations(before, lang).split()
        read_after = expand_abbreviations(after, lang).split()
        whole = expand_abbreviations(f"{before} {after}", lang).split()
        # read as one text, tugaphone drops the stop of an abbreviation that it expands
        no_stop = read_before[:-1] + [read_before[-1].rstrip(".")]
        if whole not in (read_before + read_after, no_stop + read_after):
            return True
        if no_stop[-1] == written[-1].rstrip("."):
            return False
        first = after.lstrip(" \t\n\"'“«(")[:1]
        return first.islower() or first.isdigit() and (written[-1].islower() or len(written) == 1)

    def _engine_revision(self, lang: str) -> str:
        """``tugaphone.revision(lang)``: tugaphone names the distributions that give its phonemes."""
        import tugaphone
        return tugaphone.revision(lang)


class BarranquenhoPhonemizer(BasePhonemizer):
    """Barranquenho, the Portuguese and Spanish contact variety of Barrancos, to IPA.

    The phonemes come from
    :class:`~scriptconv.phonemizers.o2ipa.Orthography2IPAPhonemizer` on the
    spec ``ext-PT-x-barranco``, which reads the whole text, so cross-word
    sandhi applies. This backend needs the ``o2i`` extra.
    """

    engine_distribution = Orthography2IPAPhonemizer.engine_distribution
    revision_distributions = Orthography2IPAPhonemizer.revision_distributions

    SUPPORTED_LANGS = ["ext-PT-x-barrancos"]
    _SPEC = "ext-PT-x-barranco"

    SUPPORTED_ALPHABETS = (Alphabet.IPA,)

    def __init__(self, alphabet: Alphabet = Alphabet.IPA):
        super().__init__(alphabet)
        self._o2i = Orthography2IPAPhonemizer()

    def phonemize_string(self, text: str, lang: str = "ext-PT-x-barrancos") -> str:
        self.get_lang(lang)
        return self._o2i.phonemize_string(text, self._SPEC)
