"""tinyvoca_ru: the vendored tiny-voca-ru G2P, with stress from stressonnx ruaccent.

The gold rows are the tables of tests/test_g2p.py of
https://github.com/yilbegan/tiny-voca-ru at commit
ce5da767253437bc7dba4c1bf1d6cfc11091b865 (Apache-2.0), in
tests/data/tinyvoca_ru_g2p_gold.json.
"""
import json
from pathlib import Path

import pytest

from scriptconv.phonemizers import Phonemizer
from scriptconv.phonemizers._thirdparty.tiny_voca_ru.g2p import phrase_phones
from scriptconv.phonemizers._thirdparty.tiny_voca_ru.symbols import PHONE_SET, SYMBOL_TO_ID, SYMBOLS
from scriptconv.phonemizers.registry import get_phonemizer_class
from scriptconv.phonemizers.tinyvoca_ru import TinyVocaRuPhonemizer, format_stress

_GOLD = json.loads((Path(__file__).parent / "data" / "tinyvoca_ru_g2p_gold.json").read_text(encoding="utf-8"))
ROWS = {text: ipa for table in _GOLD["tables"].values() for text, ipa in table.items()}

# Rows where ruaccent, read on the text without marks, stresses another vowel
# than the upstream gold. The first group is ruaccent's word stress, the second
# is a clitic or a monosyllable that upstream's own stress step (stress.py) also
# marks the way the formatter does, as the gold writes it by hand.
RUACCENT_DIFFERS = {
    "р+ужья", "облак+а", "город+а", "лес+а", "тестиров+ания", "тест+ировщик", "из-за дв+ери",
    "н+а дом", "з+а город", "п+о полю", "н+а дв+ор в+ышел м+альчик",
    "то л+и", "что д+ом", "я зн+аю", "что",
}


def phones(text: str) -> str:
    return " | ".join(" ".join(("ˈ" if level else "") + phone for phone, level in word)
                      for word in phrase_phones(text.split()))


@pytest.fixture(scope="module")
def phonemizer():
    return TinyVocaRuPhonemizer()


def test_gold_has_the_upstream_rows():
    assert len(ROWS) == 480


@pytest.mark.parametrize("text", sorted(ROWS))
def test_vendored_g2p_reads_the_upstream_gold(text):
    assert phones(text) == ROWS[text]


@pytest.mark.parametrize("text", sorted(ROWS))
def test_ruaccent_stress_gives_the_upstream_gold(phonemizer, text):
    if text in RUACCENT_DIFFERS:
        pytest.xfail("ruaccent stress differs from the upstream gold")
    assert phones(phonemizer.accentuate(text.replace("+", ""))) == ROWS[text]


def test_ruaccent_differs_on_the_listed_rows_only(phonemizer):
    differ = {text for text, ipa in ROWS.items()
              if phones(phonemizer.accentuate(text.replace("+", ""))) != ipa}
    assert differ == RUACCENT_DIFFERS


@pytest.mark.parametrize("text, expected", [
    ("+Ёлка", "Ёлка"),  # ё has no mark, stress.py canonical()
    ("д+ом", "д+ом"),
    ("дом", "д+ом"),  # one vowel takes the mark, stress.py implied()
    ("на д+ом", "на д+ом"),  # a clitic takes none, stress.py CLITICS
    ("н+а д+ом", "на д+ом"),
    ("чт+о-т+о", "чт+о-то"),  # stress.py ENCLITICS
    ("кое-кт+о", "кое-кт+о"),  # stress.py PROCLITICS
    ("не б+ыл", "н+е был"),  # stress.py NE_STRESSED
    ("Не б+ыло", "Н+е было"),
    ("не б+ыла", "не б+ыла"),
])
def test_format_stress(text, expected):
    assert format_stress(text) == expected


def test_inventory_is_the_checkpoint_order():
    assert len(SYMBOLS) == 61
    assert SYMBOLS[:5] == ("<pad>", "<bos>", "<eos>", "<sp>", "<unk>")


def test_phonemize_string(phonemizer):
    assert phonemizer.phonemize_string("Дом стоит.", "ru") == "dˈom stɐˈit"


def test_tokens_segment_has_ids_and_stress():
    segments = list(TinyVocaRuPhonemizer(tokens=True).phonemize_segments("Дом стоит. Он пришёл.", "ru"))
    assert [s.phonemes for s in segments] == [
        ("<bos>", "d", "o", "m", "<sp>", "s", "t", "ɐ", "i", "t", ".", "<eos>"),
        ("<bos>", "o", "n", "<sp>", "p", "rʲ", "i", "ʂ", "o", "l", ".", "<eos>"),
    ]
    first = segments[0]
    assert first.bounded
    assert first.streams["ids"] == tuple(SYMBOL_TO_ID[s] for s in first.phonemes)
    assert first.streams["stress"] == (0, 0, 1, 0, 0, 0, 0, 0, 1, 0, 0, 0)
    assert all(p in PHONE_SET or p.startswith("<") or p == "." for p in first.phonemes)


def test_word_break_with_tokens():
    brk = TinyVocaRuPhonemizer(tokens=True).word_break()
    assert brk.phonemes == ("<sp>",)
    assert brk.streams == {"ids": (3,), "stress": (0,)}


def test_registry_row():
    assert Phonemizer("tinyvoca_ru") is Phonemizer.TINYVOCA_RU
    assert get_phonemizer_class(Phonemizer.TINYVOCA_RU) is TinyVocaRuPhonemizer
