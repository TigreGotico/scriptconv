"""Kirshenbaum (ASCII-IPA) ↔ IPA."""
from __future__ import annotations

from scriptconv.notation.core import _unknown

__all__ = ["kirshenbaum_to_ipa", "ipa_to_kirshenbaum"]


# ---------------------------------------------------------------------------
# Kirshenbaum (ASCII-IPA) ↔ IPA
#
# Kirshenbaum is the ASCII phonetic alphabet defined by Kirshenbaum 1993
# (comp.speech), also used natively by espeak-ng. The single-character map
# below is the factual ASCII → IPA codepoint correspondence of that standard
# (index i → the IPA codepoint for ASCII 0x20+i), cross-checked against the
# espeak-ng ``ipa1[96]`` table.
# ---------------------------------------------------------------------------

# ipa1[96]: IPA codepoint for each printable ASCII char, 0x20..0x7F.
_KIRSHENBAUM_IPA1 = (
    0x20, 0x21, 0x22, 0x2b0, 0x24, 0x25, 0x0e6, 0x2c8, 0x28, 0x29, 0x27e, 0x2b, 0x2cc, 0x2d, 0x2e, 0x2f,
    0x252, 0x31, 0x32, 0x25c, 0x34, 0x35, 0x36, 0x37, 0x275, 0x39, 0x2d0, 0x2b2, 0x3c, 0x3d, 0x3e, 0x294,
    0x259, 0x251, 0x3b2, 0xe7, 0xf0, 0x25b, 0x46, 0x262, 0x127, 0x26a, 0x25f, 0x4b, 0x26b, 0x271, 0x14b, 0x254,
    0x3a6, 0x263, 0x280, 0x283, 0x3b8, 0x28a, 0x28c, 0x153, 0x3c7, 0xf8, 0x292, 0x32a, 0x5c, 0x5d, 0x5e, 0x5f,
    0x60, 0x61, 0x62, 0x63, 0x64, 0x65, 0x66, 0x261, 0x68, 0x69, 0x6a, 0x6b, 0x6c, 0x6d, 0x6e, 0x6f,
    0x70, 0x71, 0x72, 0x73, 0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7a, 0x7b, 0x7c, 0x7d, 0x303, 0x7f,
)
# Kirshenbaum symbols that map to an IPA character different from the ASCII
# input carry real phonetic meaning; identity rows (letter → itself) are kept
# so plain ASCII survives a round-trip.
_KIRSHENBAUM_TO_IPA: dict[str, str] = {
    chr(0x20 + _i): chr(_cp) for _i, _cp in enumerate(_KIRSHENBAUM_IPA1)
}
_IPA_TO_KIRSHENBAUM: dict[str, str] = {}
for _k, _ip in _KIRSHENBAUM_TO_IPA.items():
    _IPA_TO_KIRSHENBAUM.setdefault(_ip, _k)


def kirshenbaum_to_ipa(kirshenbaum: str, errors: str = "pass") -> str:
    """Convert a Kirshenbaum (ASCII-IPA) string to IPA.

    Each character is mapped independently. Characters outside the table
    pass through unchanged.

    Examples
    --------
    >>> kirshenbaum_to_ipa("S")
    'ʃ'
    >>> kirshenbaum_to_ipa("N")
    'ŋ'
    """
    return "".join(_KIRSHENBAUM_TO_IPA[ch] if ch in _KIRSHENBAUM_TO_IPA
                   else _unknown(ch, i, "kirshenbaum", errors)
                   for i, ch in enumerate(kirshenbaum))


def ipa_to_kirshenbaum(ipa: str, errors: str = "pass") -> str:
    """Convert an IPA string to Kirshenbaum (ASCII-IPA).

    Characters outside the table pass through unchanged.

    Examples
    --------
    >>> ipa_to_kirshenbaum("ʃ")
    'S'
    >>> ipa_to_kirshenbaum("ŋ")
    'N'
    """
    return "".join(_IPA_TO_KIRSHENBAUM[ch] if ch in _IPA_TO_KIRSHENBAUM
                   else _unknown(ch, i, "kirshenbaum", errors)
                   for i, ch in enumerate(ipa))
