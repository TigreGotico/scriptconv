"""X-SAMPA ↔ IPA.

X-SAMPA table from J.C. Wells, "Computer-coding the IPA: a proposed extension
  of SAMPA" (https://www.phon.ucl.ac.uk/home/sampa/x-sampa.htm).
"""
from __future__ import annotations

import re
import unicodedata

from scriptconv.notation.core import _unknown

__all__ = ["xsampa_to_ipa", "ipa_to_xsampa"]


# ---------------------------------------------------------------------------
# X-SAMPA ↔ IPA
#
# Reference: J.C. Wells, "Computer-coding the IPA: a proposed extension of
# SAMPA", https://www.phon.ucl.ac.uk/home/sampa/x-sampa.htm and its full
# article ipasam-x.pdf.  The Wikipedia table supplies the code points for the
# tone letters.  tests/test_notation_sources.py quotes them row by row.
#
# Multi-character symbols are matched longest-first in both directions.  Where
# Wells allows two spellings, the first key below is his main spelling and the
# reverse table emits it.
# ---------------------------------------------------------------------------

_XSAMPA_TO_IPA: dict[str, str] = {
    # Letters that keep their IPA value
    "a": "a", "b": "b", "c": "c", "d": "d", "e": "e", "f": "f", "g": "ɡ",
    "h": "h", "i": "i", "j": "j", "k": "k", "l": "l", "m": "m", "n": "n",
    "o": "o", "p": "p", "q": "q", "r": "r", "s": "s", "t": "t", "u": "u",
    "v": "v", "w": "w", "x": "x", "y": "y", "z": "z",
    # Pulmonic consonants
    "t`": "ʈ",
    "d`": "ɖ",
    "G\\": "ɢ",
    "?": "ʔ",
    "F": "ɱ",
    "n`": "ɳ",
    "J": "ɲ",
    "N": "ŋ",
    "N\\": "ɴ",
    "B\\": "ʙ",
    "R\\": "ʀ",
    "4": "ɾ",
    "r`": "ɽ",
    "p\\": "ɸ",
    "B": "β",
    "T": "θ",
    "D": "ð",
    "S": "ʃ",
    "Z": "ʒ",
    "s`": "ʂ",
    "z`": "ʐ",
    "C": "ç",
    "j\\": "ʝ",
    "G": "ɣ",
    "X": "χ",
    "R": "ʁ",
    "X\\": "ħ",
    "?\\": "ʕ",
    "h\\": "ɦ",
    "K": "ɬ",
    "K\\": "ɮ",
    "P": "ʋ",
    "v\\": "ʋ",
    "r\\": "ɹ",
    "r\\`": "ɻ",
    "J\\": "ɟ",
    "M\\": "ɰ",
    "l`": "ɭ",
    "L": "ʎ",
    "L\\": "ʟ",
    # Clicks
    "O\\": "ʘ",
    "|\\": "ǀ",
    "!\\": "ǃ",
    "=\\": "ǂ",
    "|\\|\\": "ǁ",
    # Implosives
    "b_<": "ɓ",
    "d_<": "ɗ",
    "J\\_<": "ʄ",
    "g_<": "ɠ",
    "G\\_<": "ʛ",
    # Vowels
    "M": "ɯ",
    "1": "ɨ",
    "}": "ʉ",
    "I": "ɪ",
    "Y": "ʏ",
    "U": "ʊ",
    "I\\": "ᵻ",
    "U\\": "ᵿ",
    "2": "ø",
    "@\\": "ɘ",
    "8": "ɵ",
    "7": "ɤ",
    "@": "ə",
    "@`": "ɚ",
    "E": "ɛ",
    "9": "œ",
    "3": "ɜ",
    "3`": "ɝ",
    "3\\": "ɞ",
    "V": "ʌ",
    "O": "ɔ",
    "{": "æ",
    "6": "ɐ",
    "&": "ɶ",
    "A": "ɑ",
    "Q": "ɒ",
    # Other symbols
    "W": "ʍ",
    "H": "ɥ",
    "H\\": "ʜ",
    "<\\": "ʢ",
    ">\\": "ʡ",
    "s\\": "ɕ",
    "z\\": "ʑ",
    "l\\": "ɺ",
    "x\\": "ɧ",
    "5": "ɫ",
    "_": "\u0361",      # tie bar
    # Suprasegmentals
    '"': "ˈ",
    "%": "ˌ",
    ":": "ː",
    ":\\": "ˑ",
    "_X": "\u0306",     # extra-short
    ".": ".",           # syllable break
    "-\\": "‿",    # linking mark
    "|": "|",           # minor group
    "||": "‖",          # major group
    # Tones and word accents
    "_T": "\u030B",
    "_H": "\u0301",
    "_M": "\u0304",
    "_L": "\u0300",
    "_B": "\u030F",
    "_R": "\u030C",
    "_/": "\u030C",
    "_F": "\u0302",
    "_\\": "\u0302",
    "_H_T": "\u1DC4",
    "_B_L": "\u1DC5",
    "_R_F": "\u1DC8",
    "_L_H": "\u030C",
    "_H_L": "\u0302",
    "_M_H_L": "\u1DC8",
    "_/_\\": "\u1DC8",
    "<T>": "˥",
    "<H>": "˦",
    "<M>": "˧",
    "<L>": "˨",
    "<B>": "˩",
    "<BT>": "˩˥",
    "<TB>": "˥˩",
    "<HT>": "˧˥",
    "<BL>": "˩˧",
    "<HTH>": "˧˥˧",
    "!": "ꜜ",
    "<!>": "ꜜ",
    "^": "ꜛ",
    "<^>": "ꜛ",
    "<R>": "↗",
    "</>": "↗",
    "<F>": "↘",
    "<\\>": "↘",
    # Diacritics
    "_0": "\u0325",     # voiceless
    "_v": "\u032C",     # voiced
    "_h": "ʰ",
    "_O": "\u0339",     # more rounded
    "_c": "\u031C",     # less rounded
    "_+": "\u031F",     # advanced
    "_-": "\u0320",     # retracted
    '_"': "\u0308",     # centralized
    "_x": "\u033D",     # mid-centralized
    "=": "\u0329",      # syllabic
    "_=": "\u0329",
    "_^": "\u032F",     # non-syllabic
    "`": "˞",      # rhoticity
    "_t": "\u0324",     # breathy voiced
    "_k": "\u0330",     # creaky voiced
    "_N": "\u033C",     # linguolabial
    "_w": "ʷ",
    "'": "ʲ",
    "_j": "ʲ",
    "_G": "ˠ",
    "_?\\": "ˤ",
    "_d": "\u032A",     # dental
    "_a": "\u033A",     # apical
    "_m": "\u033B",     # laminal
    "~": "\u0303",      # nasalized
    "_~": "\u0303",
    "_n": "ⁿ",
    "_l": "ˡ",
    "_}": "\u031A",     # no audible release
    "_e": "\u0334",     # velarized or pharyngealized
    "_r": "\u031D",     # raised
    "_o": "\u031E",     # lowered
    "_A": "\u0318",     # advanced tongue root
    "_q": "\u0319",     # retracted tongue root
    "_>": "ʼ",          # ejective
    "_?": "ʼ",
}

# Reverse: IPA → X-SAMPA (first occurrence wins).  Keys are NFD, because
# ipa_to_xsampa() decomposes its input so that ã reaches the table as a + ◌\u0303.
_IPA_TO_XSAMPA: dict[str, str] = {}
for _xs, _ip in _XSAMPA_TO_IPA.items():
    _IPA_TO_XSAMPA.setdefault(unicodedata.normalize("NFD", _ip), _xs)
_IPA_TO_XSAMPA["\u035C"] = "_"  # the tie bar may be written below as well
# A mark below may move above a letter "to avoid a descender or another
# diacritic" (Wikipedia, International Phonetic Alphabet).  The syllabic mark
# above always reads as syllabic.  The voiceless ring above reads as voiceless
# after a letter in _DESCENDERS or after a mark below, and stays unknown
# elsewhere: å is a letter of Nordic orthography, not IPA.  _DESCENDERS holds
# the letters of this table whose glyph reaches more than 0.1 em below the
# baseline in both DejaVu Sans and DejaVu Serif.
_IPA_TO_XSAMPA["\u030D"] = "="
_DESCENDERS = frozenset("jpqyŋɖɟɠɡɣɥɧɭɮɰɱɲɳɸɻɽʂʃʄʈʐʒʝβχ")
_BELOW = (202, 220)  # canonical combining classes: attached below, below

# Longest-first sorted keys for pattern matching
_XS_KEYS_SORTED = sorted(_XSAMPA_TO_IPA.keys(), key=len, reverse=True)
_IPA_KEYS_SORTED = sorted(_IPA_TO_XSAMPA.keys(), key=len, reverse=True)

# Precompiled regexes
# Wells: "we must let \ take priority", so _j\ is the tie bar and j\, not _j
# and a stray backslash.  The lookahead yields to the longer keys such as _?\.
# Wells's "language-specific tone number" (_1 to _6) matches as one symbol with
# no IPA value, so that it stays unknown and does not read as the tie bar and a
# digit.  _7 to _9 are the tie bar and a vowel.  Wells's section 24 also writes
# a falling tone as _`, and calls that set "an embarras de richesses".  It too
# has no IPA value, and a tie before the rhoticity mark would mean nothing.
_XS_RE = re.compile("|".join(
    [re.escape(k) for k in _XS_KEYS_SORTED if len(k) > 2]
    + [r"_(?=[^\\]\\)", "_[1-6]", "_`"]
    + [re.escape(k) for k in _XS_KEYS_SORTED if len(k) <= 2]))
_IPA_XS_RE = re.compile("|".join(re.escape(k) for k in _IPA_KEYS_SORTED))


def xsampa_to_ipa(xsampa: str, errors: str = "pass") -> str:
    """Convert an X-SAMPA string to IPA.

    Multi-character symbols are matched longest-first.  Unknown characters
    are passed through.  A tone number such as ``_1`` has no IPA value, so it
    counts as one unknown symbol.

    Examples
    --------
    >>> xsampa_to_ipa("S")
    'ʃ'
    >>> xsampa_to_ipa("@")
    'ə'
    """
    result = []
    pos = 0
    while pos < len(xsampa):
        m = _XS_RE.match(xsampa, pos)
        symbol = m.group(0) if m else xsampa[pos]
        if symbol in _XSAMPA_TO_IPA:
            result.append(_XSAMPA_TO_IPA[symbol])
        else:
            out = _unknown(symbol, pos, "x-sampa", errors)
            if out:
                result.append(out)
        pos += len(symbol)
    return "".join(result)


def ipa_to_xsampa(ipa: str, errors: str = "pass") -> str:
    """Convert an IPA string to X-SAMPA.

    Multi-character IPA symbols are matched longest-first.  Unknown
    characters are passed through.  The input is decomposed first, so a
    precomposed ``ã`` gives the same result as ``a`` plus a combining tilde.

    A tie bar is the underscore, which also opens a diacritic.  Where the next
    symbol would read as one, the tie is dropped: Wells calls it "more
    satisfactory to assume affricate status" than to write it.

    Examples
    --------
    >>> ipa_to_xsampa("ʃ")
    'S'
    >>> ipa_to_xsampa("ə")
    '@'
    >>> ipa_to_xsampa("kʰã")
    'k_ha~'
    >>> ipa_to_xsampa("t\u0361s")
    't_s'
    >>> ipa_to_xsampa("t\u0361θ")
    'tT'
    """
    ipa = unicodedata.normalize("NFD", ipa)
    result = []
    pos = 0
    while pos < len(ipa):
        m = _IPA_XS_RE.match(ipa, pos)
        if m:
            symbol = _IPA_TO_XSAMPA[m.group(0)]
            if result and result[-1] == "_" and _XS_RE.match("_" + symbol).group(0) != "_":
                result.pop()
            result.append(symbol)
            pos = m.end()
        elif ipa[pos] == "\u030A" and pos and (
                ipa[pos - 1] in _DESCENDERS
                or unicodedata.combining(ipa[pos - 1]) in _BELOW):
            result.append("_0")
            pos += 1
        else:
            out = _unknown(ipa[pos], pos, "x-sampa", errors)
            if out:
                result.append(out)
            pos += 1
    return "".join(result)
