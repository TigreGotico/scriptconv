"""Buckwalter ↔ Arabic script.

Buckwalter ↔ Arabic table follows Tim Buckwalter's transliteration scheme.
"""
from __future__ import annotations

import unicodedata

from scriptconv.notation.core import _unknown

__all__ = ["buckwalter_to_arabic", "arabic_to_buckwalter"]


# ---------------------------------------------------------------------------
# Buckwalter ↔ Arabic script
#
# A direct Buckwalter ↔ Arabic-script table (independent of IPA) following
# Tim Buckwalter's published Arabic transliteration scheme (a 1:1 factual
# mapping between Arabic letters and ASCII characters).
# ---------------------------------------------------------------------------

# Standard Buckwalter → Arabic Unicode
_BW_TO_ARABIC: dict[str, str] = {
    "'": "ء",  # ء hamza
    "|": "آ",  # آ alef madda
    ">": "أ",  # أ alef hamza above
    "&": "ؤ",  # ؤ waw hamza
    "<": "إ",  # إ alef hamza below
    "}": "ئ",  # ئ ya hamza
    "A": "ا",  # ا alef
    "b": "ب",  # ب ba
    "p": "ة",  # ة ta marbuta
    "t": "ت",  # ت ta
    "v": "ث",  # ث tha
    "j": "ج",  # ج jim
    "H": "ح",  # ح ha
    "x": "خ",  # خ kha
    "d": "د",  # د dal
    "*": "ذ",  # ذ dhal
    "r": "ر",  # ر ra
    "z": "ز",  # ز zayn
    "s": "س",  # س sin
    "$": "ش",  # ش shin
    "S": "ص",  # ص sad
    "D": "ض",  # ض dad
    "T": "ط",  # ط ta
    "Z": "ظ",  # ظ dha
    "E": "ع",  # ع ain
    "g": "غ",  # غ ghayn
    "f": "ف",  # ف fa
    "q": "ق",  # ق qaf
    "k": "ك",  # ك kaf
    "l": "ل",  # ل lam
    "m": "م",  # م mim
    "n": "ن",  # ن nun
    "h": "ه",  # ه ha
    "w": "و",  # و waw
    "Y": "ى",  # ى alef maqsura
    "y": "ي",  # ي ya
    # Short vowels (diacritics)
    "a": "َ",  # fatha
    "u": "ُ",  # damma
    "i": "ِ",  # kasra
    "~": "ّ",  # shadda
    "o": "ْ",  # sukun
    "F": "ً",  # tanwin fath
    "N": "ٌ",  # tanwin damm
    "K": "ٍ",  # tanwin kasr
    # Special
    "_": "ـ",  # tatweel
    "{": "ٱ",  # alef wasla
    "`": "ٰ",  # dagger (superscript) alef
}

_ARABIC_TO_BW: dict[str, str] = {v: k for k, v in _BW_TO_ARABIC.items()}
# Arabic Presentation Forms-A and -B are compatibility characters: one letter,
# or a ligature such as lam-alef, in a contextual shape.  NFKC gives the
# letters, so a presentation form takes their spelling and returns as them.
for _cp in (*range(0xFB50, 0xFE00), *range(0xFE70, 0xFF00)):
    _letters = unicodedata.normalize("NFKC", chr(_cp))
    if _letters != chr(_cp) and all(c in _ARABIC_TO_BW for c in _letters):
        _ARABIC_TO_BW[chr(_cp)] = "".join(_ARABIC_TO_BW[c] for c in _letters)


def buckwalter_to_arabic(bw: str, errors: str = "pass") -> str:
    """Convert a Buckwalter-encoded string to Arabic Unicode.

    Unknown characters are passed through unchanged.

    Examples
    --------
    >>> buckwalter_to_arabic("mrHbA")
    'مرحبا'
    """
    return "".join(_BW_TO_ARABIC[ch] if ch in _BW_TO_ARABIC
                   else _unknown(ch, i, "buckwalter", errors)
                   for i, ch in enumerate(bw))


def arabic_to_buckwalter(arabic: str, errors: str = "pass") -> str:
    """Convert an Arabic Unicode string to Buckwalter transliteration.

    Unknown characters are passed through unchanged.

    Examples
    --------
    >>> arabic_to_buckwalter("مرحبا")
    'mrHbA'
    """
    return "".join(_ARABIC_TO_BW[ch] if ch in _ARABIC_TO_BW
                   else _unknown(ch, i, "arabic", errors)
                   for i, ch in enumerate(arabic))
