"""``scriptconv.notation`` gives each name that a file of scriptconv or of a consumer imports from it."""
import importlib

import pytest

from scriptconv import notation

# module of scriptconv.notation -> the imported names that it defines; the package itself defines
# _DIRECT_PAIRS, _FROM_IPA, _TO_IPA, NOTATION_INFO and NotationInfo
IMPORTED = {
    "arpa": ["_ARPA_BASE", "_ARPA_TO_IPA", "_ARPA_VOWELS", "arpa_to_ipa", "ipa_to_arpa"],
    "buckwalter": ["arabic_to_buckwalter", "buckwalter_to_arabic"],
    "core": ["Notation", "UnknownSymbolError", "can_convert", "convert", "convert_batch", "looks_like_ipa"],
    "cotovia": ["_COTOVIA_TO_IPA", "cotovia_to_ipa", "ipa_to_cotovia"],
    "halabi": ["halabi_to_ipa", "iqra_halabi_to_ipa"],
    "kirshenbaum": ["_KIRSHENBAUM_TO_IPA", "ipa_to_kirshenbaum", "kirshenbaum_to_ipa"],
    "lexique": ["_LEXIQUE_TO_IPA", "ipa_to_lexique", "lexique_to_ipa"],
    "misaki": ["misaki_to_ipa"],
    "rfe": ["_RFE_TO_IPA", "ipa_to_rfe", "rfe_to_ipa"],
    "xsampa": ["_XSAMPA_TO_IPA", "ipa_to_xsampa", "xsampa_to_ipa"],
}


@pytest.mark.parametrize("module, name", [(module, name) for module, names in IMPORTED.items() for name in names])
def test_the_package_gives_the_object_of_the_module(module, name):
    assert getattr(notation, name) is getattr(importlib.import_module(f"scriptconv.notation.{module}"), name)


@pytest.mark.parametrize("name", ["_DIRECT_PAIRS", "_FROM_IPA", "_TO_IPA", "NOTATION_INFO", "NotationInfo"])
def test_the_package_defines_the_converter_lists(name):
    assert name in vars(notation)
