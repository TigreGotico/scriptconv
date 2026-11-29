"""Russian phonemizer for the tiny-voca-ru voice.

The G2P rules and the 61-symbol inventory of tiny-voca-ru
(https://github.com/yilbegan/tiny-voca-ru, Apache-2.0) are vendored under
:mod:`scriptconv.phonemizers._thirdparty.tiny_voca_ru`. Stress comes from the
stressonnx ``ruaccent`` model, in the ``+`` notation that the rules read.
Numbers and abbreviations are the caller's normalisation (text2spoken ``ru``).
"""
import re
from typing import Iterator, List, Optional

try:
    import stressonnx
except ImportError as e:
    raise ImportError(
        "stressonnx is required for the tinyvoca_ru phonemizer, which reads word stress with its ruaccent "
        "model. Install it with 'pip install scriptconv[stress]'.") from e

from scriptconv.phonemizers._thirdparty.tiny_voca_ru.symbols import SP, SYMBOL_TO_ID
from scriptconv.phonemizers._thirdparty.tiny_voca_ru.tokenize import (
    NothingToPronounce,
    PhoneSequence,
    pieces,
    split_sentences,
    tokenize,
)
from scriptconv.phonemizers.base import BasePhonemizer, Segment, _check_alphabet
from scriptconv.phonemizers.enums import Alphabet

__all__ = ["TinyVocaRuPhonemizer", "format_stress"]

_VOWELS = "аеёиоуыэюя"
# Words that tiny-voca-ru's stress step leaves unstressed, so that the G2P
# joins them to their host word: src/tiny_voca_ru/frontend/stress.py, lines
# 21-65, at commit ce5da767253437bc7dba4c1bf1d6cfc11091b865.
_CLITICS = frozenset((
    "без", "безо", "в", "во", "для", "до", "за", "из", "изо", "к", "ко", "на", "над", "о", "об", "обо", "от",
    "ото", "по", "под", "подо", "пред", "предо", "при", "про", "с", "со", "у", "и", "а", "но", "ни", "не",
    "же", "ж", "ли", "ль", "бы", "б"))
_ENCLITICS = frozenset(("то", "ка", "либо", "нибудь", "таки"))
_PROCLITICS = frozenset(("кое", "кой"))
# не before был, было, были takes the stress (н+е был), stress.py lines 66 and 405-416.
_NE_STRESSED = re.compile(r"(?<![а-яё+])([Нн])е(\s+[Бб])\+?(ыл[ои]?)(?![а-яё+])", re.IGNORECASE)
_WORD = re.compile(r"[а-яё+]+(?:-[а-яё+]+)*", re.IGNORECASE)
# The marks of tiny-voca-ru's clean.QUOTES that its tokenizer reads as punctuation.
_MARKS = str.maketrans({"«": '"', "»": '"', "„": '"', "“": '"', "”": '"', "‘": "'", "’": "'",
                        "[": "(", "]": ")", "―": "—", "–": "—"})
_ELLIPSIS = re.compile(r"\.{3,}")


def _is_clitic(part: str, index: int, count: int) -> bool:
    return (part in _CLITICS or (index > 0 and part in _ENCLITICS)
            or (index < count - 1 and part in _PROCLITICS))


def _format_part(part: str, clitic: bool) -> str:
    if clitic:
        return part.replace("+", "")
    part = re.sub(r"\+([ёЁ])", r"\1", part)
    if "+" in part or "ё" in part.lower():
        return part
    vowels = [i for i, c in enumerate(part.lower()) if c in _VOWELS]
    if len(vowels) != 1:
        return part
    return part[:vowels[0]] + "+" + part[vowels[0]:]


def format_stress(text: str) -> str:
    """*text* with ruaccent's ``+`` marks in tiny-voca-ru's convention.

    A ``+`` stands before the stressed vowel, ``ё`` carries no mark, a word of
    one vowel takes a mark, a clitic (``на``, ``-то``, ``кое-``) takes none,
    and ``не`` before ``был``, ``было`` or ``были`` takes the stress of the verb.
    """
    def word(match: "re.Match[str]") -> str:
        parts = match.group().split("-")
        return "-".join(_format_part(p, _is_clitic(p.lower().replace("+", ""), i, len(parts)))
                        for i, p in enumerate(parts))
    return _NE_STRESSED.sub(r"\1+е\2\3", _WORD.sub(word, text))


class TinyVocaRuPhonemizer(BasePhonemizer):
    """Russian text to the IPA phones of tiny-voca-ru, one phone per token.

    :meth:`phonemize_string` writes ``ˈ`` before a stressed vowel and a space
    between phonetic words. With ``tokens=True`` each segment is the voice's
    token sequence, ``<bos>`` phones ``<sp>`` phones ``<eos>``, with the
    ``ids`` and ``stress`` (0 or 1) streams in step.

    Args:
        alphabet (Alphabet): must be :attr:`Alphabet.IPA`.
        model (Optional[str]): the stressonnx model id, ``ruaccent`` by default.
        tokens (bool): yield the voice's token segments.
    """

    owned_stages = frozenset({"diacritize"})
    revision_distributions = ("stressonnx",)

    def __init__(self, alphabet: Alphabet = Alphabet.IPA, model: Optional[str] = None, tokens: bool = False):
        _check_alphabet(self, alphabet, [Alphabet.IPA])
        super().__init__(alphabet)
        self.model = model or "ruaccent"
        self.tokens_mode = tokens

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        return cls.match_lang(target_lang, ["ru-RU"])

    def accentuate(self, text: str) -> str:
        """*text* with ``+`` stress marks, as the vendored G2P reads them."""
        text = _ELLIPSIS.sub("…", text.translate(_MARKS))
        return format_stress(stressonnx.stress(text, "ru", model=self.model, notation="plus"))

    def tokens(self, text: str) -> PhoneSequence:
        """The voice's token sequence for *text*: symbols, ids and stress.

        Raises:
            NothingToPronounce: If *text* has no Russian word.
        """
        return tokenize(pieces(self.accentuate(text)))

    def _words(self, text: str) -> List[str]:
        out = []
        for is_punct, value in pieces(self.accentuate(text)):
            if not is_punct:
                out.extend("".join(("ˈ" if level else "") + phone for phone, level in word) for word in value)
        return out

    def phonemize_string(self, text: str, lang: str) -> str:
        self.get_lang(lang)
        return " ".join(self._words(text))

    def phonemize_segments(self, text: str, lang: str) -> Iterator[Segment]:
        """One segment per sentence; with ``tokens=True`` a bounded token segment with its streams."""
        self.get_lang(lang)
        if not self.tokens_mode:
            yield from super().phonemize_segments(text, lang)
            return
        for sentence in split_sentences(text):
            try:
                read = self.tokens(sentence)
            except NothingToPronounce:
                continue
            yield Segment(read.symbols, streams={"ids": read.ids, "stress": read.stress},
                          bounded=True, text=sentence)

    def word_break(self) -> Segment:
        """``<sp>`` with its id with ``tokens=True``, else a space."""
        if self.tokens_mode:
            return Segment((SP,), streams={"ids": (SYMBOL_TO_ID[SP],), "stress": (0,)})
        return Segment((" ",), streams={"stress": (0,)})
