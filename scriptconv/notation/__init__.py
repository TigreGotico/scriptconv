"""Phoneme-notation transcoding — IPA ↔ ARPABET, IPA ↔ X-SAMPA,
IPA ↔ Lexique, IPA ↔ Kirshenbaum, Buckwalter ↔ Arabic script.

All tables are pure Python data; zero runtime dependencies.  Each notation has
its own module, whose docstring cites the source of its table.  ``core`` holds
what they share.  This module lists which converters exist and the fidelity
metadata of each notation.
"""
from __future__ import annotations

from dataclasses import dataclass

from scriptconv.notation.arpa import _ARPA_BASE, _ARPA_TO_IPA, _ARPA_VOWELS, arpa_to_ipa, ipa_to_arpa
from scriptconv.notation.buckwalter import arabic_to_buckwalter, buckwalter_to_arabic
from scriptconv.notation.core import (Notation, UnknownSymbolError, can_convert, convert, convert_batch,
                                      looks_like_ipa)
from scriptconv.notation.cotovia import _COTOVIA_TO_IPA, cotovia_to_ipa, ipa_to_cotovia
from scriptconv.notation.halabi import halabi_to_ipa, iqra_halabi_to_ipa
from scriptconv.notation.kirshenbaum import _KIRSHENBAUM_TO_IPA, ipa_to_kirshenbaum, kirshenbaum_to_ipa
from scriptconv.notation.lexique import _LEXIQUE_TO_IPA, ipa_to_lexique, lexique_to_ipa
from scriptconv.notation.misaki import misaki_to_ipa
from scriptconv.notation.rfe import _RFE_TO_IPA, ipa_to_rfe, rfe_to_ipa
from scriptconv.notation.xsampa import _XSAMPA_TO_IPA, ipa_to_xsampa, xsampa_to_ipa

__all__ = [
    "Notation",
    "NotationInfo",
    "NOTATION_INFO",
    "convert",
    "can_convert",
    "convert_batch",
    "arpa_to_ipa",
    "ipa_to_arpa",
    "xsampa_to_ipa",
    "ipa_to_xsampa",
    "buckwalter_to_arabic",
    "arabic_to_buckwalter",
    "lexique_to_ipa",
    "ipa_to_lexique",
    "kirshenbaum_to_ipa",
    "ipa_to_kirshenbaum",
    "cotovia_to_ipa",
    "ipa_to_cotovia",
    "rfe_to_ipa",
    "ipa_to_rfe",
    "halabi_to_ipa",
    "misaki_to_ipa",
    "iqra_halabi_to_ipa",
    "looks_like_ipa",
]


# ---------------------------------------------------------------------------
# Converter registry — the single source of truth for supported paths.
#
# _TO_IPA / _FROM_IPA hold the IPA-pivot notations; anything registered in
# both can convert to anything else in the other (routed through IPA).
# _DIRECT_PAIRS holds non-IPA pairs (Buckwalter ↔ Arabic script).
# ---------------------------------------------------------------------------

_TO_IPA: dict[Notation, "callable"] = {
    Notation.HALABI: halabi_to_ipa,
    Notation.MISAKI: misaki_to_ipa,
    Notation.ARPA: arpa_to_ipa,
    Notation.XSAMPA: xsampa_to_ipa,
    Notation.LEXIQUE: lexique_to_ipa,
    Notation.KIRSHENBAUM: kirshenbaum_to_ipa,
    Notation.COTOVIA: cotovia_to_ipa,
    Notation.RFE: rfe_to_ipa,
}
_FROM_IPA: dict[Notation, "callable"] = {
    Notation.ARPA: ipa_to_arpa,
    Notation.XSAMPA: ipa_to_xsampa,
    Notation.LEXIQUE: ipa_to_lexique,
    Notation.KIRSHENBAUM: ipa_to_kirshenbaum,
    Notation.COTOVIA: ipa_to_cotovia,
    Notation.RFE: ipa_to_rfe,
}
_DIRECT_PAIRS: dict[tuple[Notation, Notation], "callable"] = {
    (Notation.BUCKWALTER, Notation.ARABIC): buckwalter_to_arabic,
    (Notation.ARABIC, Notation.BUCKWALTER): arabic_to_buckwalter,
}


# ---------------------------------------------------------------------------
# NotationInfo — queryable fidelity metadata (fidelity is data, not prose)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class NotationInfo:
    """Fidelity metadata for a phoneme notation, relative to the IPA hub.

    A conversion is **lossless** when it passes this test for every symbol of
    its source inventory.  Both converters run with ``errors="strict"`` and
    with their other options at the defaults:

    1. The symbol converts, and every output symbol is in the target
       inventory.  An unmapped symbol passed through does not count, and
       neither does a table row whose output is not in that inventory.
    2. The reverse conversion returns the input.  Where the notation's
       reference gives two spellings of one symbol, the first spelling counts
       as the input.

    The source inventory of ``lossless_to_ipa`` is the notation's own symbol
    set.  The source inventory of ``lossless_from_ipa`` is the 1993 IPA Chart
    as X-SAMPA lists it, each symbol taken alone, so a flag makes no claim about
    a sequence of symbols.  A notation with no converter in the direction under
    test is not lossless in that direction.

    The conversion graph gives each IPA edge the flag of its direction.  The
    Buckwalter and Arabic-script edges pass the same test, so they are
    lossless too.  For them, an Arabic presentation form is a second spelling
    of the letters that NFKC gives.

    Attributes
    ----------
    notation:
        The :class:`Notation` this describes.
    lossless_to_ipa:
        ``<notation> → IPA`` is lossless.
    lossless_from_ipa:
        ``IPA → <notation>`` is lossless.
    token_separated:
        ``True`` when symbols are whitespace-separated tokens (ARPABET) rather
        than a contiguous string (IPA, X-SAMPA, Kirshenbaum, Lexique).
    reference:
        Citation for the mapping table.
    """

    notation: Notation
    lossless_to_ipa: bool
    lossless_from_ipa: bool
    token_separated: bool
    reference: str


NOTATION_INFO: dict[Notation, NotationInfo] = {
    Notation.ARPA: NotationInfo(
        Notation.ARPA, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=True,
        reference="http://www.speech.cs.cmu.edu/cgi-bin/cmudict; "
                  "https://en.wikipedia.org/wiki/ARPABET",
    ),
    Notation.XSAMPA: NotationInfo(
        Notation.XSAMPA, lossless_to_ipa=True, lossless_from_ipa=True,
        token_separated=False,
        reference="Wells, Computer-coding the IPA: a proposed extension of "
                  "SAMPA, https://www.phon.ucl.ac.uk/home/sampa/x-sampa.htm",
    ),
    Notation.LEXIQUE: NotationInfo(
        Notation.LEXIQUE, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="New & Pallier, Manuel de Lexique 3 v3.11, Tableau 2 (CC BY-SA 4.0)",
    ),
    Notation.KIRSHENBAUM: NotationInfo(
        Notation.KIRSHENBAUM, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="Kirshenbaum 1993 ASCII-IPA standard (comp.speech)",
    ),
    Notation.COTOVIA: NotationInfo(
        Notation.COTOVIA, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="Universidade de Vigo GTM Cotovía TTS (fonemas.cpp)",
    ),
    Notation.RFE: NotationInfo(
        Notation.RFE, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="RFE phonetic alphabet (Revista de Filología Española, 1915)",
    ),
    Notation.HALABI: NotationInfo(
        Notation.HALABI, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="Phonetic alphabet of Nawar Halabi's Arabic-Phonetiser "
                  "(mantoq G2P inventory); one-directional to IPA",
    ),
    Notation.MISAKI: NotationInfo(
        Notation.MISAKI, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="hexgrad/misaki EN_PHONES.md; one-directional to IPA",
    ),
    Notation.BUCKWALTER: NotationInfo(
        Notation.BUCKWALTER, lossless_to_ipa=False, lossless_from_ipa=False,
        token_separated=False,
        reference="Tim Buckwalter Arabic transliteration scheme",
    ),
}
