"""The notation names, the error policy that all converters share, the routing
between notations, and the detection of IPA text.
"""
from __future__ import annotations

import re
from collections.abc import Generator, Iterable
from enum import Enum

__all__ = [
    "Notation",
    "UnknownSymbolError",
    "convert",
    "can_convert",
    "convert_batch",
    "looks_like_ipa",
]


class Notation(str, Enum):
    """Supported phoneme notation systems."""

    IPA = "ipa"
    ARPA = "arpa"
    XSAMPA = "x-sampa"
    BUCKWALTER = "buckwalter"
    ARABIC = "arabic"  # Arabic script (target/source for BW)
    LEXIQUE = "lexique"  # Lexique one-char-per-phoneme French notation
    KIRSHENBAUM = "kirshenbaum"  # ASCII-IPA (espeak-ng native notation)
    COTOVIA = "cotovia"  # Universidade de Vigo Cotovía TTS notation (gl)
    RFE = "rfe"
    HALABI = "halabi"  # Halabi Arabic-Phonetiser phoneme notation (ar)
    MISAKI = "misaki"  # misaki and Kokoro phoneme codes (en)

    def __repr__(self) -> str:
        return f"Notation.{self.name}"


class UnknownSymbolError(ValueError):
    """A symbol has no mapping in the requested notation (``errors="strict"``)."""

    def __init__(self, symbol: str, position: int, notation: str):
        self.symbol = symbol
        self.position = position
        self.notation = notation
        super().__init__(
            f"no {notation} mapping for {symbol!r} at position {position}")

    def __reduce__(self):
        return type(self), (self.symbol, self.position, self.notation), self.__dict__


_ERROR_POLICIES = ("pass", "replace", "strict", "ignore")

# The characters with the Unicode White_Space property (PropList.txt).  A space
# separates words in every notation, so each converter keeps it under every
# policy.  str.isspace() is wider: it also holds U+001C to U+001F.
_WHITE_SPACE = frozenset(
    "\t\n\v\f\r \x85\xa0\u1680" + "".join(map(chr, range(0x2000, 0x200B)))
    + "\u2028\u2029\u202f\u205f\u3000")
_WHITE_SPACE_RE = re.compile("[" + "".join(sorted(_WHITE_SPACE)) + "]+")


def _unknown(symbol: str, position: int, notation: str, errors: str,
             replacement: str = "?") -> str:
    """Resolve one unmapped symbol according to the codecs-style policy."""
    if symbol in _WHITE_SPACE:
        return symbol
    if errors == "pass":
        return symbol
    if errors == "replace":
        return replacement
    if errors == "ignore":
        return ""
    if errors == "strict":
        raise UnknownSymbolError(symbol, position, notation)
    raise ValueError(f"errors must be one of {_ERROR_POLICIES}, not {errors!r}")


def _transcode(text: str, pattern: re.Pattern, table: dict[str, str],
               notation: str, errors: str) -> str:
    """Map *text* through *table*, matching *pattern* (longest key first) at each position."""
    result = []
    pos = 0
    while pos < len(text):
        m = pattern.match(text, pos)
        if m:
            result.append(table[m.group(0)])
            pos = m.end()
        else:
            out = _unknown(text[pos], pos, notation, errors)
            if out:
                result.append(out)
            pos += 1
    return "".join(result)


# ---------------------------------------------------------------------------
# convert — facade routing through IPA where no direct map exists
# ---------------------------------------------------------------------------

def convert(text: str, src: str | Notation, dst: str | Notation,
            errors: str = "pass") -> str:
    """Convert *text* from *src* notation to *dst* notation.

    *src* and *dst* are :class:`Notation` members or their values.  The route
    comes from :data:`scriptconv.graph.DEFAULT_GRAPH`: a notation pair goes
    through IPA (``arpa`` → ``ipa`` → ``x-sampa``), Buckwalter ↔ Arabic is
    direct.  Raises :class:`ValueError` for an unknown notation or a pair with
    no route.
    """
    src = Notation(src)
    dst = Notation(dst)
    if src == dst:
        return text
    from scriptconv.graph import DEFAULT_GRAPH
    try:
        return DEFAULT_GRAPH.convert(text, src.value, dst.value, errors=errors)
    except UnknownSymbolError:
        raise
    except ValueError:
        raise ValueError(f"Unsupported conversion: {src!r} → {dst!r}") from None


# ---------------------------------------------------------------------------
# can_convert — predicate for supported conversion paths
# ---------------------------------------------------------------------------

_NOTATION_VALUES = {n.value for n in Notation}


def can_convert(src: str | Notation, dst: str | Notation) -> bool:
    """Return ``True`` if a conversion from *src* to *dst* is supported.

    A notation to itself is no conversion and gives ``False``, unlike
    :meth:`scriptconv.graph.ConversionGraph.can_convert`.

    Examples
    --------
    >>> can_convert("arpa", "ipa")
    True
    >>> can_convert("arpa", "x-sampa")
    True
    >>> can_convert("buckwalter", "ipa")
    False
    """
    src = Notation(src)
    dst = Notation(dst)
    if src == dst:
        return False
    from scriptconv.graph import DEFAULT_GRAPH
    try:
        route = DEFAULT_GRAPH.route(src.value, dst.value)
    except ValueError:
        return False
    # Only a route that stays on notation nodes counts.
    return all(e.src in _NOTATION_VALUES and e.dst in _NOTATION_VALUES
               for e in route)


# ---------------------------------------------------------------------------
# convert_batch — line-by-line generator
# ---------------------------------------------------------------------------

def convert_batch(
    lines: Iterable[str],
    src: str | Notation,
    dst: str | Notation,
) -> Generator[str, None, None]:
    """Convert each line from *src* to *dst* notation.

    Line endings are stripped; a blank line is yielded empty.

    Examples
    --------
    >>> list(convert_batch(["HH AH0 L OW1", "", "AY1"], "arpa", "ipa"))
    ['həloʊ', '', 'aɪ']
    """
    _src = Notation(src)
    _dst = Notation(dst)
    for line in lines:
        stripped = line.rstrip("\n\r")
        if not stripped:
            yield stripped
        else:
            yield convert(stripped, _src, _dst)


# ---------------------------------------------------------------------------
# looks_like_ipa — heuristic notation detection
# ---------------------------------------------------------------------------

# Characters distinctive to IPA transcription: IPA Extensions and Spacing
# Modifier Letters (U+0250-02FF), combining diacritics U+0363-036F, Phonetic
# Extensions and its Supplement (U+1D00-1DBF), and the combining marks IPA uses
# for nasalisation, syllabicity and ties.  Basic Latin letters and the Greek
# letters IPA borrows (β, θ, χ) carry no signal: ordinary text has them too.
_IPA_DISTINCTIVE = re.compile("[\u0250-\u02ff\u0363-\u036f\u1d00-\u1dbf"
                              "\u0303\u0329\u032a\u0325\u030a\u0361\u035c]")


def looks_like_ipa(text: str) -> bool:
    """Whether *text* holds a character distinctive to IPA (``ɑ``, ``ʃ``, ``ː``, ``ˈ``, nasalisation).

    A transcription written only with letters that IPA shares with Latin
    (``"pat"``) gives ``False``, so use this to guard against IPA where
    orthography is expected, not to prove that a string is not IPA.

    Examples
    --------
    >>> looks_like_ipa("pʰɑtʃ")
    True
    >>> looks_like_ipa("ˈhɛloʊ")
    True
    >>> looks_like_ipa("hello")
    False
    """
    return _IPA_DISTINCTIVE.search(text) is not None
