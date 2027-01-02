"""The ids of ``Notation``, ``Alphabet``, ``REPRESENTATIONS`` and the collections keyed by them.

Each value is wire format or a graph node, so name, value and order are pinned as literals.
"""
import pickle

import pytest

from scriptconv import DEFAULT_GRAPH, NOTATION_INFO, REPRESENTATIONS, Notation
from scriptconv.phonemizers import Alphabet

NOTATION = [
    ("IPA", "ipa"), ("ARPA", "arpa"), ("XSAMPA", "x-sampa"), ("BUCKWALTER", "buckwalter"), ("ARABIC", "arabic"),
    ("LEXIQUE", "lexique"), ("KIRSHENBAUM", "kirshenbaum"), ("COTOVIA", "cotovia"), ("RFE", "rfe"),
    ("HALABI", "halabi"), ("MISAKI", "misaki"),
]

ALPHABET = [
    ("UNICODE", "unicode"), ("IPA", "ipa"), ("ARPA", "arpa"), ("SAMPA", "sampa"), ("XSAMPA", "x-sampa"),
    ("RFE", "rfe"), ("HANGUL", "hangul"), ("KANA", "kana"), ("HIRA", "hira"), ("HEPBURN", "hepburn"),
    ("KUNREI", "kunrei"), ("NIHON", "nihon"), ("PINYIN", "pinyin"), ("BOPOMOFO", "bopomofo"), ("ERAAB", "eraab"),
    ("COTOVIA", "cotovia"), ("HANZI", "hanzi"), ("BUCKWALTER", "buckwalter"), ("HALABI", "halabi"),
    ("CANGJIE", "cangjie"), ("VOSK", "vosk"), ("MISAKI", "misaki"), ("GRAPHEMES", "graphemes"),
    ("AFRICA_G2P", "africa_g2p"),
]

# key, id, kind, script, system, reference
REPRESENTATION_ROWS = [
    ("ipa", "ipa", "notation", None, None, "International Phonetic Alphabet"),
    ("arpa", "arpa", "notation", None, None, "ARPABET"),
    ("x-sampa", "x-sampa", "notation", None, None, "X-SAMPA"),
    ("lexique", "lexique", "notation", None, None, "Lexique 383"),
    ("kirshenbaum", "kirshenbaum", "notation", None, None, "Kirshenbaum ASCII-IPA"),
    ("cotovia", "cotovia", "notation", None, None, "Cotovía (Galician TTS)"),
    ("rfe", "rfe", "notation", None, None, "Revista de Filología Española"),
    ("halabi", "halabi", "notation", None, "halabi", "Halabi Arabic-Phonetiser phoneme inventory"),
    ("misaki", "misaki", "notation", None, "misaki", "misaki and Kokoro phoneme codes"),
    ("buckwalter", "buckwalter", "notation", "Latn", None, "Buckwalter Arabic transliteration"),
    ("arabic", "arabic", "orthography", "Arab", None, "Arabic script"),
    ("japanese", "japanese", "orthography", "Jpan", "japanese", "ordinary mixed Japanese orthography (kanji+kana)"),
    ("hira", "hira", "orthography", "Hira", None, "Hiragana"),
    ("kana", "kana", "orthography", "Kana", None, "Katakana"),
    ("hangul", "hangul", "orthography", "Hang", None, "Hangul syllable blocks"),
    ("jamo", "jamo", "orthography", "Hang", None, "decomposed jamo (form is the jamo-form convention)"),
    ("hanzi", "hanzi", "orthography", "Hani", None, "Chinese characters"),
    ("cangjie", "cangjie", "orthography", "Hani", None, "Cangjie5 input codes (glyph shape)"),
    ("pinyin", "pinyin", "orthography", "Latn", "pinyin", "Hanyu Pinyin romanization"),
    ("bopomofo", "bopomofo", "orthography", "Bopo", None, "Zhuyin fuhao"),
]

NOTATION_INFO_KEYS = ["arpa", "x-sampa", "lexique", "kirshenbaum", "cotovia", "rfe", "halabi", "misaki",
                      "buckwalter"]

EDGES = [
    ("halabi", "ipa"), ("misaki", "ipa"), ("arpa", "ipa"), ("x-sampa", "ipa"), ("lexique", "ipa"),
    ("kirshenbaum", "ipa"), ("cotovia", "ipa"), ("rfe", "ipa"), ("ipa", "arpa"), ("ipa", "x-sampa"),
    ("ipa", "lexique"), ("ipa", "kirshenbaum"), ("ipa", "cotovia"), ("ipa", "rfe"), ("buckwalter", "arabic"),
    ("arabic", "buckwalter"), ("hira", "kana"), ("kana", "hira"), ("hangul", "jamo"), ("japanese", "hira"),
    ("japanese", "kana"), ("hanzi", "pinyin"), ("hanzi", "bopomofo"), ("hanzi", "cangjie"),
]


@pytest.mark.parametrize("enum, members", [(Notation, NOTATION), (Alphabet, ALPHABET)])
def test_the_members_of_the_enum(enum, members):
    # __members__ also lists an alias, which iteration hides
    assert [(name, member.value) for name, member in enum.__members__.items()] == members
    for name, value in members:
        member = enum(value)
        assert member is enum[name]
        assert type(member.value) is str
        assert member == value
        assert pickle.loads(pickle.dumps(member)) is member


def test_the_text_of_a_member():
    assert repr(Notation.XSAMPA) == "Notation.XSAMPA"
    assert str(Notation.XSAMPA) == "Notation.XSAMPA"
    assert repr(Alphabet.XSAMPA) == "<Alphabet.XSAMPA: 'x-sampa'>"
    assert str(Alphabet.XSAMPA) == "Alphabet.XSAMPA"


def test_the_representations():
    assert [(key, r.id, r.kind, r.script, r.system, r.reference)
            for key, r in REPRESENTATIONS.items()] == REPRESENTATION_ROWS


def test_the_collections_keyed_by_an_id():
    assert [notation.value for notation in NOTATION_INFO] == NOTATION_INFO_KEYS
    assert [(edge.src, edge.dst) for edge in DEFAULT_GRAPH.edges] == EDGES
    assert DEFAULT_GRAPH.nodes == sorted(row[0] for row in REPRESENTATION_ROWS)


def test_the_ids_that_the_definitions_share():
    # graph: _notation_edges and frontend: TextFrontend.register make graph nodes from these values: one id, one node
    notation, alphabet, nodes = {m.value for m in Notation}, {m.value for m in Alphabet}, set(REPRESENTATIONS)
    assert notation & alphabet & nodes == {"ipa", "arpa", "x-sampa", "rfe", "cotovia", "buckwalter", "halabi",
                                           "misaki"}
    assert (notation & nodes) - alphabet == {"arabic", "lexique", "kirshenbaum"}
    assert (alphabet & nodes) - notation == {"hangul", "kana", "hira", "pinyin", "bopomofo", "hanzi", "cangjie"}
    assert (notation & alphabet) - nodes == set()
