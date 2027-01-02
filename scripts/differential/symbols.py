"""Every entry of the notation and script-label tables through its converter.

The keys come from ``tests/differential/symbols.json``, which :func:`tables` writes from the
modules, so the records do not depend on where a table lives.

:func:`tables` sees each module-level mapping, set, list and tuple of :mod:`scriptconv.notation` and of each
module in it, of any name, and ``_LABEL_MAP`` of :mod:`scriptconv.scripts`. It stops at one that has no converter here and no
reason in ``_NOT_TABLES``. It does not see a table inside a function or a class, a table written as a
string or a regular expression, or a table of another module.
"""
import importlib
import json
import pkgutil
from collections.abc import Mapping
from collections.abc import Set as AbstractSet

from differential.common import call
from differential.corpus import CORPUS
from scriptconv import notation, scripts

SYMBOLS = CORPUS.with_name("symbols.json")

# table name -> the way its keys are read
_CONVERTER_OF = {
    "_XSAMPA_TO_IPA": "xsampa_to_ipa", "_IPA_TO_XSAMPA": "ipa_to_xsampa",
    "_KIRSHENBAUM_TO_IPA": "kirshenbaum_to_ipa", "_IPA_TO_KIRSHENBAUM": "ipa_to_kirshenbaum",
    "_RFE_TO_IPA": "rfe_to_ipa", "_IPA_TO_RFE": "ipa_to_rfe",
    "_LEXIQUE_TO_IPA": "lexique_to_ipa", "_IPA_TO_LEXIQUE": "ipa_to_lexique",
    "_COTOVIA_TO_IPA": "cotovia_to_ipa", "_IPA_TO_COTOVIA": "ipa_to_cotovia",
    "_ARPA_BASE": "arpa_to_ipa", "_ARPA_TO_IPA": "arpa_to_ipa", "_ARPA_VOWELS": "arpa_to_ipa",
    "_CMUDICT_UNSTRESSED": "arpa_to_ipa", "_CMUDICT_SPELLING": "cmudict_spelling",
    "_ARPA_SYLLABIC": "arpa_syllabic", "_IPA_TO_ARPA": "ipa_to_arpa",
    "_GLIDE_SPELLINGS": "ipa_to_arpa", "_STRESS_MARKS": "ipa_to_arpa",
    "_BW_TO_ARABIC": "buckwalter_to_arabic", "_ARABIC_TO_BW": "arabic_to_buckwalter",
    "_HALABI_CONSONANTS": "halabi_to_ipa", "_HALABI_VOWELS": "halabi_to_ipa",
    "_HALABI_MULTI": "halabi_tokens", "_MISAKI_TO_IPA": "misaki_to_ipa",
    "_IQRA_CONSONANTS": "iqra_halabi_to_ipa", "_IQRA_VOWELS": "iqra_halabi_to_ipa",
    "_IQRA_NOTATION": "iqra_halabi_to_ipa",
    "_DESCENDERS": "voiceless_ring", "_WHITE_SPACE": "white_space",
    "_LABEL_MAP": "normalize_script_tag",
}
_SORTED_KEYS = "the keys of a table, sorted for its regular expression"
# collections of the notation modules that are no table of symbols, each with the reason
_NOT_TABLES = {
    "NOTATION_INFO": "one description per notation, recorded whole in the tables record",
    "_TO_IPA": "the converter functions", "_FROM_IPA": "the converter functions",
    "_DIRECT_PAIRS": "the converter functions",
    "_ERROR_POLICIES": "the values of the errors argument",
    "_NOTATION_VALUES": "the values of the Notation enum",
    "_BELOW": "two Unicode combining class numbers",
    "_DIPHTHONG_ROWS": "built from _ARPA_BASE, which is a table",
    "_KIRSHENBAUM_IPA1": "the code points that build _KIRSHENBAUM_TO_IPA, which is a table",
    "_CV_KEYS_SORTED": _SORTED_KEYS, "_IPA_ARPA_KEYS_SORTED": _SORTED_KEYS,
    "_IPA_CV_KEYS_SORTED": _SORTED_KEYS, "_IPA_FOR_LX_SORTED": _SORTED_KEYS,
    "_IPA_KEYS_SORTED": _SORTED_KEYS, "_IPA_RFE_KEYS_SORTED": _SORTED_KEYS,
    "_RFE_KEYS_SORTED": _SORTED_KEYS, "_XS_KEYS_SORTED": _SORTED_KEYS,
}


def tables():
    """``{table: sorted keys}`` of every table; stops at a collection that is not accounted for."""
    modules = [notation] + [importlib.import_module(f"scriptconv.notation.{module.name}")
                            for module in pkgutil.iter_modules(vars(notation).get("__path__", []))]
    found = {name: value for module in modules for name, value in vars(module).items()
             if not name.startswith("__") and name not in _NOT_TABLES
             and isinstance(value, (Mapping, AbstractSet, list, tuple))}
    # a table that lives elsewhere goes under the same key here
    if "_LABEL_MAP" in vars(scripts):
        found["_LABEL_MAP"] = scripts._LABEL_MAP
    unknown = sorted(found.keys() - _CONVERTER_OF.keys())
    if unknown:
        raise SystemExit(f"differential: no converter is set for {unknown}. Add one to _CONVERTER_OF in "
                         "scripts/differential/symbols.py, or give the reason in _NOT_TABLES.")
    return {name: sorted(chr(key) if isinstance(key, int) else key for key in value)
            for name, value in found.items()}


def _read(converter, symbol):
    """What *converter* gives for the table key *symbol*, alone and in the context that reads it."""
    if converter == "arpa_syllabic":
        return call(notation.ipa_to_arpa, f"ˈ{notation.arpa_to_ipa(symbol)}ɑ", stress=True, errors="strict")
    if converter == "cmudict_spelling":
        return call(notation.ipa_to_arpa, notation.arpa_to_ipa(symbol), stress=True)
    if converter == "halabi_tokens":
        return call(notation.halabi_to_ipa, f"b{symbol}a")
    if converter == "voiceless_ring":
        return call(notation.ipa_to_xsampa, symbol + "\u030a")
    if converter == "white_space":
        return call(notation.xsampa_to_ipa, symbol, errors="strict")
    if converter == "normalize_script_tag":
        return [call(scripts.normalize_script_tag, form) for form in (symbol, f" {symbol.upper()} ")]
    if converter == "halabi_to_ipa":
        return [call(notation.halabi_to_ipa, [symbol]), call(notation.halabi_to_ipa, [symbol, "_dbl_"])]
    function = getattr(notation, converter)
    if converter == "arpa_to_ipa":
        return [call(function, symbol), call(function, symbol + "1", stress=True)]
    if converter == "ipa_to_arpa":
        return [call(function, symbol), call(function, f"ˈ{symbol}ɑ", stress=True)]
    return call(function, symbol)


def symbol_records():
    for name, symbols in json.loads(SYMBOLS.read_text(encoding="utf-8")).items():
        yield {"type": "symbols", "backend": name,
               "result": {symbol: _read(_CONVERTER_OF[name], symbol) for symbol in symbols}}
    own = {"AA": "x", "AA1": "y", "B": "z"}
    yield {"type": "symbols", "backend": "arpa_to_ipa table", "result": [
        call(notation.arpa_to_ipa, "AA AA1 AA2 B ZH QQ", table=own, **extra)
        for extra in ({}, {"stress": True}, {"errors": "strict"}, {"errors": "ignore"})]}
