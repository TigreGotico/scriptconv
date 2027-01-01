"""misaki and Kokoro phoneme codes → IPA.

Misaki table from hexgrad/misaki, EN_PHONES.md
  (https://github.com/hexgrad/misaki/blob/main/EN_PHONES.md): "`A`: [...]
  Expands to `eɪ` in IPA.", "`I`: [...] Expands to `aɪ` in IPA.", "`W`: [...]
  Expands to `aʊ` in IPA.", "`Y`: [...] Expands to `ɔɪ` in IPA.", "`O`: [...]
  Expands to `oʊ` in IPA.", "`Q`: [...] Expands to `əʊ` in IPA.", "`ʤ`: [...]
  merges `dʒ`", "`ʧ`: [...] merges `tʃ`", "`ᵊ`: Small schwa, muted version of
  `ə`". For `ᵻ` the page gives no IPA value ("A sound somewhere in between `ə`
  and `ɪ`"), so it passes through.
"""
from __future__ import annotations

__all__ = ["misaki_to_ipa"]


_MISAKI_TO_IPA = str.maketrans({
    "A": "eɪ", "I": "aɪ", "W": "aʊ", "Y": "ɔɪ", "O": "oʊ", "Q": "əʊ",
    "ʤ": "dʒ", "ʧ": "tʃ", "ᵊ": "ə",
})


def misaki_to_ipa(misaki: str, errors: str = "pass") -> str:
    """Expand the misaki codes of *misaki* to IPA; every other symbol is IPA
    already and stays as it is.

    >>> misaki_to_ipa("hˈA ʤˈʌmp")
    'hˈeɪ dʒˈʌmp'

    *errors* is accepted for the conversion graph and has no effect: misaki
    has no symbol outside this table and IPA.
    """
    return misaki.translate(_MISAKI_TO_IPA)
