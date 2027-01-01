"""Halabi and IqraEval phoneme notations → IPA."""
from __future__ import annotations

from scriptconv.notation.core import _WHITE_SPACE, _WHITE_SPACE_RE, _unknown

__all__ = ["halabi_to_ipa", "iqra_halabi_to_ipa"]


# ---------------------------------------------------------------------------
# Halabi → IPA
#
# Mantoq is the phonetic alphabet of Nawar Halabi's Arabic-Phonetiser (the
# inventory emitted by the mantoq G2P pipeline): an ASCII phoneme notation
# with Buckwalter-derived consonant letters (deviating where the phoneme set
# requires — "^" is θ here, "v" a loan phoneme), stress/emphatic-free short
# and long vowels ("a"/"aa"/"aaaa"), a gemination marker ``_dbl_`` and a word
# separator ``_+_``.  The token→IPA mapping below is authored in-house from
# the inventory's phonetic values — the phonetiser CODE is CC BY-NC and lives
# elsewhere; a factual symbol table is not encumbered by it.  Published
# models trained on mantoq sequences make this notation worth transcoding.
# One-directional: IPA → halabi is not defined.
#
# Naming and lineage: this notation originates in Nawar Halabi's
# Arabic-Phonetiser (2016, CC BY-NC 4.0), written for his Arabic speech
# corpus. The mantoq package wraps that phonetiser (with a diacritizer);
# phoonnx and scriptconv vendor mantoq; the IqraEval shared task generates
# its reference phonemes with the same rules (Interspeech 2025,
# doi:10.21437/Interspeech.2025-2411 — "we employed the phonetizer
# introduced by Nawar Halabi"). One engine, several package names — the
# notation is named for its author, not for any wrapper.
# ---------------------------------------------------------------------------

_HALABI_CONSONANTS: dict[str, str] = {
    "b": "b", "t": "t", "^": "θ", "j": "d͡ʒ", "H": "ħ", "x": "x",
    "d": "d", "*": "ð", "r": "r", "z": "z", "s": "s", "$": "ʃ",
    "S": "sˤ", "D": "dˤ", "T": "tˤ", "Z": "ðˤ", "E": "ʕ", "g": "ɣ",
    "f": "f", "q": "q", "k": "k", "l": "l", "m": "m", "n": "n",
    "h": "h", "w": "w", "y": "j", "v": "v",
}

_HALABI_VOWELS: dict[str, str] = {
    "a": "a", "aa": "aː", "aaaa": "aːː",
    "i": "i", "ii": "iː",
    "u": "u", "uu": "uː",
    # Emphatic-context allophones of the raw Halabi phonetiser. mantoq's g2p
    # folds them to the plain forms above; the HALABI and IQRA edges keep them.
    "A": "ɑ", "AA": "ɑː",
    "I": "ɪ", "II": "ɪː",
    "U": "ʊ", "UU": "ʊː",
}

_HALABI_MULTI = ("_dbl_", "_+_", "_sil_", "_eos_", "_pad_",
                 "aaaa", "aa", "ii", "uu", "AA", "II", "UU")


def _tokenize_halabi(text: str) -> list[str]:
    tokens = []
    i = 0
    while i < len(text):
        for sym in _HALABI_MULTI:
            if text.startswith(sym, i):
                tokens.append(sym)
                i += len(sym)
                break
        else:
            tokens.append(text[i])
            i += 1
    return tokens


def halabi_to_ipa(halabi: str | list[str], errors: str = "pass") -> str:
    """Convert a Halabi-notation phoneme string to IPA.

    ``_dbl_`` lengthens/geminates the preceding symbol (``ː``), ``_+_``
    becomes a space, ``<`` is the glottal stop.  Unknown characters follow
    the ``errors`` policy.

    Examples
    --------
    >>> halabi_to_ipa("s a l aa m")
    's a l aː m'
    >>> halabi_to_ipa("b_dbl_a")
    'bːa'

    The inventory's special tokens are honoured: ``_sil_`` becomes a space,
    ``_eos_``/``_pad_`` are dropped.
    """
    # a pre-tokenized sequence (as returned by the mantoq package's g2p)
    # is consumed directly — joining tokens into a string is ambiguous
    # ("a"+"aa" and "aa"+"a" both join to "aaa")
    tokens = _tokenize_halabi(halabi) if isinstance(halabi, str) else halabi
    out: list[str] = []
    last_tok = None
    for pos, tok in enumerate(tokens):
        if tok == "_dbl_":
            # upstream emits _dbl_ only by splitting a doubled CONSONANT
            # (mantoq buck/tokenization.py: `phon not in vowels and
            # phon[0] == phon[1]`); geminate it with a length mark.  A
            # vowel+_dbl_ sequence does not occur in genuine mantoq output
            # and is left unchanged.
            if out and last_tok in _HALABI_CONSONANTS \
                    and not out[-1].endswith("ː"):
                out[-1] += "ː"
            continue
        if tok in ("_sil_", "_+_"):
            out.append(" ")
            last_tok = None
            continue
        if tok in ("_eos_", "_pad_"):
            last_tok = None
            continue
        if tok == "<":
            out.append("ʔ")
            last_tok = tok
            continue
        if tok in _HALABI_VOWELS:
            out.append(_HALABI_VOWELS[tok])
        elif tok in _HALABI_CONSONANTS:
            out.append(_HALABI_CONSONANTS[tok])
        elif tok in _WHITE_SPACE or tok in ".,;:!?()[]{}\"'":
            out.append(tok)
            last_tok = None
            continue
        else:
            res = _unknown(tok, pos, "halabi", errors)
            if res:
                out.append(res)
            last_tok = None
            continue
        last_tok = tok
    return "".join(out)


# ---------------------------------------------------------------------------
# IqraEval phoneme_ref -> IPA
#
# The IqraEval shared task (Interspeech 2025, doi:10.21437/Interspeech.2025-2411
# — "we employed the phonetizer introduced by Nawar Halabi") scores against a
# space-separated ``phoneme_ref`` column that is the raw Halabi phonetiser
# output with the stress/vowel-realization digits, the ``+`` word separator
# and the ``sil`` pause token stripped — but, unlike mantoq's own
# ``simplify_phonemes``, keeping the emphatic-allophone uppercase vowels
# (``A``/``AA``/``I``/``II``/``U``/``UU``) and gemination as a literal doubled
# consonant letter (``bb``, ``nn``, …) rather than a ``_dbl_`` marker. Table
# verified symbol-by-symbol against a 5,050-row IqraEval/Iqra_train sample by
# TigreGotico/arbtok's ``scripts/benchmark_iqraeval.py``; reproduced here
# (same license posture as ``halabi_to_ipa`` above: a factual symbol table,
# not the CC BY-NC phonetiser code).
# ---------------------------------------------------------------------------

_IQRA_CONSONANTS: dict[str, str] = {
    "b": "b", "t": "t", "^": "θ", "j": "dʒ", "H": "ħ", "x": "x", "d": "d",
    "*": "ð", "r": "r", "z": "z", "s": "s", "$": "ʃ", "S": "sˤ", "D": "dˤ",
    "T": "tˤ", "Z": "ðˤ", "E": "ʕ", "g": "ɣ", "f": "f", "q": "q", "k": "k",
    "l": "l", "m": "m", "n": "n", "h": "h", "w": "w", "y": "j", "<": "ʔ",
}
_IQRA_VOWELS: dict[str, str] = {
    "a": "a", "aa": "aː", "A": "ɑ", "AA": "ɑː",
    "i": "i", "ii": "iː", "I": "ɪ", "II": "ɪː",
    "u": "u", "uu": "uː", "U": "ʊ", "UU": "ʊː",
}
_IQRA_NOTATION: dict[str, str] = dict(_IQRA_VOWELS)
for _sym, _ipa in _IQRA_CONSONANTS.items():
    _IQRA_NOTATION[_sym] = _ipa
    _IQRA_NOTATION[_sym * 2] = _ipa + "ː"  # gemination: doubled token, shadda


def iqra_halabi_to_ipa(tokens: str, errors: str = "pass") -> str:
    """Convert IqraEval-flavored (already digit/separator/sil-stripped)
    space-separated Halabi tokens to IPA.

    Unlike :func:`halabi_to_ipa` (which targets mantoq's own simplified,
    lowercase-only inventory), this keeps the emphatic-allophone uppercase
    vowels distinct and reads gemination off a literal doubled consonant
    letter — the ``phoneme_ref`` convention.  Unknown tokens follow the
    ``errors`` policy (``"pass"`` by default: passed through verbatim).
    A space separates two phones, and ``phoneme_ref`` has no word boundary,
    so the output has no space.

    Examples
    --------
    >>> iqra_halabi_to_ipa("f ii h i x A y r aa t u n")
    'fiːhixɑjraːtun'
    """
    out = []
    for pos, tok in enumerate(t for t in _WHITE_SPACE_RE.split(tokens) if t):
        ipa = _IQRA_NOTATION.get(tok)
        if ipa is not None:
            out.append(ipa)
        else:
            res = _unknown(tok, pos, "halabi", errors, replacement=f"{{{{{tok}}}}}")
            if res:
                out.append(res)
    return "".join(out)
