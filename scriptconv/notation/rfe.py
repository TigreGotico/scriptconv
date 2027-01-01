"""RFE (Revista de Filología Española) ↔ IPA."""
from __future__ import annotations

import re

from scriptconv.notation.core import _transcode

__all__ = ["rfe_to_ipa", "ipa_to_rfe"]


# ---------------------------------------------------------------------------
# RFE (Revista de Filología Española) ↔ IPA
#
# The RFE phonetic alphabet (Navarro Tomás, Revista de Filología Española,
# 1915) is the traditional transcription system of Spanish and Romance
# philology. This is its core, well-attested inventory; rare interdental and
# variant diacritic symbols from the full standard are omitted. Symbols are
# matched longest-first (combining-mark symbols before their base letters).
# Reference: RFE Phonetic Alphabet
# (https://en.wikipedia.org/wiki/RFE_Phonetic_Alphabet).
# ---------------------------------------------------------------------------

_RFE_TO_IPA: dict[str, str] = {
    # Combining-mark symbols (longest-match first)
    "r̄": "r",    # r + macron = alveolar trill (plain r = tap ɾ)
    "n̮": "ɲ",   # n + breve below = palatal nasal ɲ
    "l̮": "ʎ",   # l + breve below = palatal lateral ʎ
    # Palatal / postalveolar
    "ĉ": "tʃ",   # ĉ = tʃ
    "š": "ʃ",    # š = ʃ
    "ž": "ʒ",    # ž = ʒ
    "ŷ": "ɟʝ",  # ŷ = ɟʝ (voiced palatal affricate)
    "ñ": "ɲ",    # ñ = ɲ
    "y": "ʝ",         # y = ʝ
    "j": "j",              # j = j
    # Spanish approximant/fricative allophones
    "ƀ": "β",    # ƀ = β
    "đ": "ð",    # đ = ð
    "ǥ": "ɣ",    # ǥ = ɣ
    # Other consonants
    "θ": "θ",    # θ = θ
    "x": "x",
    "ł": "ɫ",    # ł = ɫ (velarized l)
    "ŋ": "ŋ",    # ŋ = ŋ
    "w": "w",
    "h": "h",
    "b": "b",
    "p": "p",
    "t": "t",
    "d": "d",
    "k": "k",
    "g": "ɡ",         # g = ɡ (script g, matching the other tables)
    "f": "f",
    "v": "v",
    "s": "s",
    "z": "z",
    "m": "m",
    "n": "n",
    "l": "l",
    "r": "ɾ",         # r = tap ɾ
    # Vowels
    "a": "a", "e": "e", "i": "i", "o": "o", "u": "u",
    "ə": "ə",    # ə = ə
}

# Reverse: IPA → RFE. First-wins deduplicates; pin the canonical RFE spellings
# for the palatal nasal (ñ) and the trill/tap pair.
_IPA_TO_RFE: dict[str, str] = {}
for _rfe, _ip in _RFE_TO_IPA.items():
    _IPA_TO_RFE.setdefault(_ip, _rfe)
_IPA_TO_RFE["ɲ"] = "ñ"   # ɲ → ñ (canonical, not the n̮ variant)

_RFE_KEYS_SORTED = sorted(_RFE_TO_IPA.keys(), key=len, reverse=True)
_RFE_RE = re.compile("|".join(re.escape(x) for x in _RFE_KEYS_SORTED))
_IPA_RFE_KEYS_SORTED = sorted(_IPA_TO_RFE.keys(), key=len, reverse=True)
_IPA_RFE_RE = re.compile("|".join(re.escape(x) for x in _IPA_RFE_KEYS_SORTED))


def rfe_to_ipa(rfe: str, errors: str = "pass") -> str:
    """Convert an RFE (Revista de Filología Española) string to IPA.

    Multi-character symbols are matched longest-first. Characters outside the
    table pass through unchanged.

    Examples
    --------
    >>> rfe_to_ipa("š")
    'ʃ'
    >>> rfe_to_ipa("kaša")
    'kaʃa'
    """
    return _transcode(rfe, _RFE_RE, _RFE_TO_IPA, "rfe", errors)


def ipa_to_rfe(ipa: str, errors: str = "pass") -> str:
    """Convert an IPA string to RFE (Revista de Filología Española) notation.

    Multi-character IPA symbols are matched longest-first. Characters outside
    the table pass through unchanged.

    Examples
    --------
    >>> ipa_to_rfe("ʃ")
    'š'
    >>> ipa_to_rfe("ɲ")
    'ñ'
    """
    return _transcode(ipa, _IPA_RFE_RE, _IPA_TO_RFE, "rfe", errors)
