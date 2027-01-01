"""Cotovía ↔ IPA."""
from __future__ import annotations

import re

from scriptconv.notation.core import _transcode

__all__ = ["cotovia_to_ipa", "ipa_to_cotovia"]


# ---------------------------------------------------------------------------
# Cotovía ↔ IPA
#
# Cotovía is the internal phoneme notation of the Universidade de Vigo GTM
# Cotovía TTS system (Galician/Spanish). The table is the phoneme symbol map
# from its ``fonemas.cpp``. Symbols are matched longest-first (``tS``, ``rr``
# before single characters). The silence/pause marker (``#``) is a boundary
# token, not a phoneme, and is intentionally excluded.
# ---------------------------------------------------------------------------

_COTOVIA_TO_IPA: dict[str, str] = {
    # Double-character symbols first (longest-match ordering)
    "tS": "tʃ",
    "rr": "r",    # trill (single "r" is the tap ɾ)
    "jj": "ʎ",
    # Consonants
    "B": "β",
    "D": "ð",
    "G": "ɣ",
    "J": "ɲ",
    "N": "ŋ",
    "S": "ʃ",
    "T": "θ",
    "Z": "ʎ",
    "L": "ʎ",     # canonical Cotovía symbol for the palatal lateral
    "b": "b",
    "d": "d",
    "f": "f",
    "g": "ɡ",
    "k": "k",
    "l": "l",
    "m": "m",
    "n": "n",
    "p": "p",
    "r": "ɾ",     # tap
    "s": "s",
    "t": "t",
    "x": "x",
    "X": "x",
    # Vowels
    "E": "ɛ",
    "O": "ɔ",
    "a": "a",
    "e": "e",
    "i": "i",
    "o": "o",
    "u": "u",
    # Glides
    "j": "j",
    "w": "w",
}

# Reverse: IPA → Cotovía. First-wins deduplicates the symbols that share an IPA
# value; pin ʎ → "L" (the standard Cotovía palatal-lateral symbol) and x → "x".
_IPA_TO_COTOVIA: dict[str, str] = {}
for _cv, _ip in _COTOVIA_TO_IPA.items():
    _IPA_TO_COTOVIA.setdefault(_ip, _cv)
_IPA_TO_COTOVIA["ʎ"] = "L"
_IPA_TO_COTOVIA["x"] = "x"

_CV_KEYS_SORTED = sorted(_COTOVIA_TO_IPA.keys(), key=len, reverse=True)
_CV_RE = re.compile("|".join(re.escape(s) for s in _CV_KEYS_SORTED))
_IPA_CV_KEYS_SORTED = sorted(_IPA_TO_COTOVIA.keys(), key=len, reverse=True)
_IPA_CV_RE = re.compile("|".join(re.escape(s) for s in _IPA_CV_KEYS_SORTED))


def cotovia_to_ipa(cotovia: str, errors: str = "pass") -> str:
    """Convert a Cotovía phoneme string to IPA.

    Multi-character symbols are matched longest-first. Characters outside the
    table pass through unchanged.

    Examples
    --------
    >>> cotovia_to_ipa("tS")
    'tʃ'
    >>> cotovia_to_ipa("karro")
    'karo'
    """
    return _transcode(cotovia, _CV_RE, _COTOVIA_TO_IPA, "cotovia", errors)


def ipa_to_cotovia(ipa: str, errors: str = "pass") -> str:
    """Convert an IPA string to Cotovía notation.

    Multi-character IPA symbols are matched longest-first. Characters outside
    the table pass through unchanged.

    Examples
    --------
    >>> ipa_to_cotovia("tʃ")
    'tS'
    >>> ipa_to_cotovia("ʎ")
    'L'
    """
    return _transcode(ipa, _IPA_CV_RE, _IPA_TO_COTOVIA, "cotovia", errors)
