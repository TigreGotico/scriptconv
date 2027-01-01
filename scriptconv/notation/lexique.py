"""Lexique ↔ IPA.

Lexique phoneme-code table from:
  New, B. & Pallier, C. — Manuel de Lexique 3, v3.11, Tableau 2 (p. 12).
  Lexique383, https://github.com/chrplr/openlexicon, CC BY-SA 4.0.
  Key: N=ɲ (palatal nasal, e.g. agneau), G=ŋ (velar nasal, e.g. camping),
  °=schwa élidable, 3=schwa non-élidable, x=/x/ (Spanish loanword jota).
"""
from __future__ import annotations

import re

from scriptconv.notation.core import _transcode, _unknown

__all__ = ["lexique_to_ipa", "ipa_to_lexique"]


# ---------------------------------------------------------------------------
# Lexique ↔ IPA
#
# Lexique uses a one-character-per-phoneme code for French.
# Source: New, B. & Pallier, C. — Manuel de Lexique 3 v3.11, Tableau 2
# (https://github.com/chrplr/openlexicon), CC BY-SA 4.0.
#
# Critical disambiguation verified against the official table (p. 12):
#   N → ɲ  (palatal nasal; examples: agneau, vigne)
#   G → ŋ  (velar nasal, English loanwords; example: camping)
#   ° → ə  (schwa élidable)
#   3 → ə  (schwa non-élidable; distinct in input but same IPA target)
#   x → x  (velar fricative, Spanish loanwords; example: jota)
# ---------------------------------------------------------------------------

_LEXIQUE_TO_IPA: dict[str, str] = {
    # Vowels
    "a": "a",    # bat, plat
    "i": "i",    # lit, émis
    "y": "y",    # lu
    "u": "u",    # roue
    "o": "o",    # peau, mot  (o fermé)
    "O": "ɔ",    # éloge, fort  (o ouvert)
    "e": "e",    # été  (e fermé)
    "E": "ɛ",    # paire, treize  (e ouvert)
    "°": "ə",    # schwa élidable (abordera)
    "2": "ø",    # deux  (eu fermé)
    "9": "œ",    # œuf, peur  (eu ouvert)
    "5": "ɛ̃",   # cinq, linge  (voyelle nasale in)
    "1": "œ̃",   # un, parfum  (voyelle nasale un)
    "@": "ɑ̃",   # ange  (voyelle nasale an)
    "§": "ɔ̃",   # on, savon  (voyelle nasale on)
    "3": "ə",    # schwa non-élidable (parvenu)
    # Semi-vowels (glides)
    "j": "j",    # yeux, paille
    "8": "ɥ",    # huit, lui
    "w": "w",    # oui, nouer
    # Consonants
    "p": "p",    # père, soupe
    "b": "b",    # bon, robe
    "t": "t",    # terre, vite
    "d": "d",    # dans, aide
    "k": "k",    # carré, laque
    "g": "ɡ",    # gare, bague
    "f": "f",    # feu, neuf
    "v": "v",    # vous, rêve
    "s": "s",    # sale, dessous
    "z": "z",    # zéro, maison
    "S": "ʃ",    # chat, tâche
    "Z": "ʒ",    # gilet, mijoter
    "m": "m",    # main, femme
    "n": "n",    # nous, tonne
    "N": "ɲ",    # agneau, vigne  (consonne nasale palatale)
    "l": "l",    # lent, sol
    "R": "ʁ",    # rue, venir
    "x": "x",    # jota (emprunt espagnol)
    "G": "ŋ",    # camping  (ng, emprunt anglais)
}

# Reverse: IPA → Lexique (first-occurrence wins for ties like ə → °)
_IPA_TO_LEXIQUE: dict[str, str] = {}
for _lx, _ip in _LEXIQUE_TO_IPA.items():
    if _ip not in _IPA_TO_LEXIQUE:
        _IPA_TO_LEXIQUE[_ip] = _lx

# Longest-first sorted keys
_IPA_FOR_LX_SORTED = sorted(_IPA_TO_LEXIQUE.keys(), key=len, reverse=True)

# Precompiled regex
_IPA_LX_RE = re.compile("|".join(re.escape(s) for s in _IPA_FOR_LX_SORTED))


def lexique_to_ipa(lexique: str, errors: str = "pass") -> str:
    """Convert a Lexique phoneme-code string to IPA.

    Each Lexique phoneme is exactly one character; they are read left-to-right
    with no separator.  Unknown characters are passed through unchanged.

    Source: New & Pallier, Manuel de Lexique 3 v3.11, Tableau 2 (CC BY-SA 4.0).

    Examples
    --------
    >>> lexique_to_ipa("b§ZuR")
    'bɔ̃ʒuʁ'
    >>> lexique_to_ipa("v5")
    'vɛ̃'
    """
    result = []
    for i, ch in enumerate(lexique):
        mapped = _LEXIQUE_TO_IPA.get(ch)
        result.append(mapped if mapped is not None
                      else _unknown(ch, i, "lexique", errors))
    return "".join(result)


def ipa_to_lexique(ipa: str, errors: str = "pass") -> str:
    """Convert an IPA string to Lexique phoneme codes.

    Matches longest IPA symbol first.  Unknown characters are passed through
    unchanged.  The conversion is French-centric; symbols outside the Lexique
    inventory are not representable.

    Source: New & Pallier, Manuel de Lexique 3 v3.11, Tableau 2 (CC BY-SA 4.0).

    Examples
    --------
    >>> ipa_to_lexique("bɔ̃ʒuʁ")
    'b§ZuR'
    >>> ipa_to_lexique("dø")
    'd2'
    """
    return _transcode(ipa, _IPA_LX_RE, _IPA_TO_LEXIQUE, "lexique", errors)
