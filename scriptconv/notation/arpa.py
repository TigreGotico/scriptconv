"""ARPABET ↔ IPA.

ARPABET table derived from chorusai/arpa2ipa
  (https://github.com/chorusai/arpa2ipa), licensed Apache-2.0, with values
  checked against the CMU Pronouncing Dictionary phone set and the ARPABET
  table that dictionary refers to for IPA.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Optional

from scriptconv.notation.core import _WHITE_SPACE, _WHITE_SPACE_RE, UnknownSymbolError, _unknown

__all__ = ["arpa_to_ipa", "ipa_to_arpa"]


# ---------------------------------------------------------------------------
# ARPABET ↔ IPA
#
# Table derived from chorusai/arpa2ipa
# (https://github.com/chorusai/arpa2ipa), licensed Apache-2.0.
#
# Stress digits (0/1/2) are stripped on ARPA→IPA and not re-added on
# IPA→ARPA (lossy in that direction; they have no IPA equivalent here).
#
# The CMU Pronouncing Dictionary defines each phone by a keyword and points to
# the ARPABET table on Wikipedia for IPA values, so both are the reference:
#   http://www.speech.cs.cmu.edu/cgi-bin/cmudict
#   https://en.wikipedia.org/wiki/ARPABET
# tests/test_notation_sources.py quotes them row by row.
# ---------------------------------------------------------------------------

# Base ARPA→IPA (without stress digit variants; those are added below)
_ARPA_BASE: dict[str, str] = {
    # Monophthongs
    "AO": "ɔ",
    "AA": "ɑ",
    "IY": "i",
    "UW": "u",
    "EH": "ɛ",
    "IH": "ɪ",
    "UH": "ʊ",
    "AH": "ʌ",   # AH0 → ə handled separately
    "AE": "æ",
    "AX": "ə",
    "IX": "ɨ",
    "UX": "ʉ",
    # Diphthongs
    "EY": "eɪ",
    "AY": "aɪ",
    "OW": "oʊ",
    "AW": "aʊ",
    "OY": "ɔɪ",
    # R-colored vowels
    "ER": "ɝ",   # ER0 → ɚ handled separately
    "AXR": "ɚ",
    # Stops
    "P": "p",
    "B": "b",
    "T": "t",
    "D": "d",
    "K": "k",
    "G": "ɡ",   # script g U+0261 — canonical IPA, matches X-SAMPA/Lexique tables
    # Affricates
    "CH": "tʃ",
    "JH": "dʒ",
    # Fricatives
    "F": "f",
    "V": "v",
    "TH": "θ",
    "DH": "ð",
    "S": "s",
    "Z": "z",
    "SH": "ʃ",
    "ZH": "ʒ",
    "HH": "h",
    "H": "h",
    # Nasals
    "M": "m",
    "EM": "m̩",
    "N": "n",
    "EN": "n̩",
    "NG": "ŋ",
    "ENG": "ŋ̍",
    # Liquids
    "L": "l",
    "EL": "l̩",
    "R": "ɹ",
    "DX": "ɾ",
    "NX": "ɾ̃",
    # Semivowels
    "W": "w",
    "WH": "ʍ",
    "Y": "j",
    "Q": "ʔ",
}

# CMUdict has no AX or AXR: it spells those two phones as unstressed AH and ER
# (COMMA is AH0, "letter" ends in ER0).
_CMUDICT_UNSTRESSED = {"AH0": "ə", "ER0": "ɚ"}
_CMUDICT_SPELLING = {"AX": "AH", "AXR": "ER"}

# Build full lookup with stress variants
_ARPA_TO_IPA: dict[str, str] = {}
for _arpa, _ipa in _ARPA_BASE.items():
    _ARPA_TO_IPA[_arpa] = _ipa
    for _stress in ("0", "1", "2"):
        _key = _arpa + _stress
        _ARPA_TO_IPA[_key] = _CMUDICT_UNSTRESSED.get(_key, _ipa)

# Reverse: IPA → ARPA (base form, no stress digit).
# Multi-char IPA values are deduplicated; keep first.
_IPA_TO_ARPA: dict[str, str] = {}
for _arpa, _ipa in _ARPA_BASE.items():
    if _ipa not in _IPA_TO_ARPA:
        _IPA_TO_ARPA[_ipa] = _arpa
# Accept ASCII "g" (U+0067) as well as canonical script "ɡ" (U+0261) on input.
_IPA_TO_ARPA.setdefault("g", "G")
# Broader spellings of ARPABET phones, accepted on input only.
_IPA_TO_ARPA.setdefault("e", "EH")
_IPA_TO_ARPA.setdefault("r", "R")
_IPA_TO_ARPA.setdefault("ɜr", "ER")
_IPA_TO_ARPA.setdefault("ər", "AXR")
_IPA_TO_ARPA.setdefault("ɫ̩", "EL")
# The tie bar joins the two symbols of an affricate, above or below the letters.
for _tie in ("\u0361", "\u035C"):
    _IPA_TO_ARPA.setdefault("t" + _tie + "ʃ", "CH")
    _IPA_TO_ARPA.setdefault("d" + _tie + "ʒ", "JH")
# A diphthong written with a tie bar or a non-syllabic mark on its glide reads
# as the plain sequence of the same row, and the glide may be ɪ/i or ʊ/u.
# The SSB əʊ row reads as OW as the GA oʊ row does, so it takes the same forms.
_GLIDE_SPELLINGS = {"ɪ": "ɪi", "ʊ": "ʊu"}
_DIPHTHONG_ROWS = [(_arpa, *_ARPA_BASE[_arpa])
                   for _arpa in ("AY", "EY", "OW", "AW", "OY")]
_DIPHTHONG_ROWS.append(("OW", "ə", "ʊ"))
for _arpa, _nucleus, _glide in _DIPHTHONG_ROWS:
    for _g in _GLIDE_SPELLINGS[_glide]:
        _IPA_TO_ARPA.setdefault(_nucleus + _g + "\u032F", _arpa)
        for _tie in ("\u0361", "\u035C"):
            _IPA_TO_ARPA.setdefault(_nucleus + _tie + _g, _arpa)
# Bare/long NURSE vowel (non-rhotic British ɜ, ɜː) has no dedicated ARPA symbol —
# ARPABET is rhotic-only, so it collapses onto the same "ER" as the r-colored ɝ.
_IPA_TO_ARPA.setdefault("ɜː", "ER")
_IPA_TO_ARPA.setdefault("ɜ", "ER")
# British (SSB) GOAT diphthong: ARPABET is GA-based so OW round-trips as oʊ,
# but əʊ is the same phoneme in RP/SSB transcriptions.
_IPA_TO_ARPA.setdefault("əʊ", "OW")
# British LOT vowel: GA merges it into ɑ (AA); ɒ has no ARPA symbol of its own.
_IPA_TO_ARPA.setdefault("ɒ", "AA")

# Precompiled regex for IPA → ARPA (longest-first)
_IPA_ARPA_KEYS_SORTED = sorted(_IPA_TO_ARPA.keys(), key=len, reverse=True)
_IPA_ARPA_RE = re.compile("|".join(re.escape(s) for s in _IPA_ARPA_KEYS_SORTED))

# ARPABET vowel class — the symbols that carry stress digits.
_ARPA_VOWELS = {"AO", "AA", "IY", "UW", "EH", "IH", "UH", "AH", "AE", "AX",
                "IX", "UX", "EY", "AY", "OW", "AW", "OY", "ER", "AXR"}
# Syllabic consonants: the nucleus of a syllable that has no ARPABET vowel.
_ARPA_SYLLABIC = {"EM", "EN", "ENG", "EL"}
_STRESS_MARKS = {"ˈ": "1", "ˌ": "2"}  # IPA primary/secondary stress


def arpa_to_ipa(arpa_sequence: str, errors: str = "pass",
                stress: bool = False, table: Optional[Mapping[str, str]] = None) -> str:
    """Convert a space-separated ARPABET sequence to an IPA string.

    With ``stress=True``, ARPABET stress digits are preserved as IPA stress
    marks placed immediately before the stressed vowel's symbol: ``AH1`` →
    ``ˈʌ``, ``AH2`` → ``ˌʌ``, ``AH0`` → unmarked (a purely notational,
    reversible convention — no syllabification is performed).  With the
    default ``stress=False`` the digits are stripped.  ``errors`` selects the
    unknown-token policy: ``"pass"`` (default) keeps the token, ``"replace"``
    substitutes ``?``, ``"ignore"`` drops it, ``"strict"`` raises
    :class:`UnknownSymbolError`.  ``table`` maps ARPABET tokens to IPA and
    replaces the built-in table for this call; a token takes its own key
    first, then its key without the trailing stress digit.

    Examples
    --------
    >>> arpa_to_ipa("HH AH0 L OW1")
    'həloʊ'
    """
    lookup = _ARPA_TO_IPA if table is None else table
    tokens = [tok for tok in _WHITE_SPACE_RE.split(arpa_sequence) if tok]
    result = []
    for i, tok in enumerate(tokens):
        mark = ""
        if stress and tok[-1:] in ("1", "2") and tok[:-1] in _ARPA_VOWELS:
            mark = "ˈ" if tok[-1] == "1" else "ˌ"
        ipa = lookup.get(tok)
        if ipa is None:
            # strip trailing digit and retry
            stripped = tok.rstrip("012")
            ipa = lookup.get(stripped)
        if ipa is None:
            ipa = _unknown(tok, i, "arpa", errors)
            mark = ""
        result.append(mark + ipa)
    return "".join(result)


def ipa_to_arpa(ipa_string: str, unknown: str = "?",
                errors: str = "replace", stress: bool = False) -> str:
    """Convert an IPA string to a space-separated ARPABET sequence.

    Matches the longest IPA symbol first.  With ``stress=True``, a stress mark
    (``ˈ``/``ˌ``) becomes the digit ``1``/``2`` of the next vowel, after any
    onset, and an unmarked vowel takes ``0``: the reverse of
    :func:`arpa_to_ipa` with ``stress=True``.  With ``stress=False`` every
    stress mark is dropped.

    ``errors`` selects the unknown-symbol policy.  The default ``"replace"``
    writes *unknown*; ``unknown=""`` drops the symbol.  Except under
    ``"strict"``, combining marks and modifier letters qualify the phoneme
    before them and are dropped.  ``"strict"`` raises on a mark with no
    ARPABET value, on a stress mark that no vowel follows, and on a stress
    mark whose syllable has a syllabic consonant (``EL``, ``EM``, ``EN``,
    ``ENG``) and no vowel.  White_Space characters are dropped: ARPABET tokens
    are space-separated, so the output keeps no word boundary.

    Examples
    --------
    >>> ipa_to_arpa("həloʊ")
    'HH AX L OW'
    >>> ipa_to_arpa("ɸ")
    '?'
    >>> ipa_to_arpa("ɛ ɛ")
    'EH EH'
    """
    tokens = []
    pending_stress = ""
    stress_pos = 0
    pos = 0
    while pos < len(ipa_string):
        if ipa_string[pos] in _STRESS_MARKS:
            if stress:
                pending_stress = _STRESS_MARKS[ipa_string[pos]]
                stress_pos = pos
            pos += 1
            continue
        m = _IPA_ARPA_RE.match(ipa_string, pos)
        if m:
            tok = _IPA_TO_ARPA[m.group(0)]
            # ARPABET has no stress digit for a syllabic consonant, and the
            # next vowel is in another syllable.
            if pending_stress and errors == "strict" and tok in _ARPA_SYLLABIC:
                raise UnknownSymbolError(ipa_string[stress_pos], stress_pos, "arpa")
            if stress and tok in _ARPA_VOWELS:
                # Stress-aware output follows CMUdict spelling for exact
                # round-trips; extended-ARPABET AX and AXR input normalizes
                # to AH0 and ER0 (documented residue).
                tok = _CMUDICT_SPELLING.get(tok, tok) + (pending_stress or "0")
                pending_stress = ""
            tokens.append(tok)
            pos = m.end()
        else:
            ch = ipa_string[pos]
            if ch in _WHITE_SPACE:
                # A stress mark does not cross into the next word.
                if pending_stress and errors == "strict":
                    raise UnknownSymbolError(ipa_string[stress_pos], stress_pos, "arpa")
                pending_stress = ""
            elif errors != "strict" and unicodedata.category(ch) in ("Mn", "Mc", "Me", "Lm", "Sk"):
                # A diacritic or suprasegmental qualifies the phoneme before
                # it and has no ARPABET token of its own.
                pass
            else:
                effective = "ignore" if (errors == "replace" and not unknown) else errors
                out = _unknown(ch, pos, "arpa", effective, replacement=unknown)
                if out:
                    tokens.append(out)
            pos += 1
    if pending_stress and errors == "strict":
        raise UnknownSymbolError(ipa_string[stress_pos], stress_pos, "arpa")
    return " ".join(tokens)
