"""A dash between two phrases reaches a voice as a clause symbol, and so do other marks when the voice asks for them.

Before, a keep_punctuation voice read "Paul — mon frère — arrive" as one run of words with no pause. With
pause_at_all_marks, a bracket, an ellipsis, a list bullet and the other dashes give a symbol too. The marks inside a
word or a number stay no break.
"""
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers import get_phonemizer
from scriptconv.phonemizers.base import BasePhonemizer
from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.marks import split_clauses
from scriptconv.phonemizers.phrases import split_phrases


class Upper(BasePhonemizer):
    """The words in capitals, with the punctuation that reaches the backend."""

    def phonemize_string(self, text, lang):
        return " ".join(text.upper().split())


class Owner(Upper):
    """A backend that reads the marks with its own rules."""

    owned_stages = frozenset({"normalize"})


def read(text, cls=Upper, keep=True, lang="fr", pause=False):
    phonemizer = cls()
    phonemizer.keep_punctuation = keep
    phonemizer.pause_at_all_marks = pause
    return ["".join(sentence) for sentence in phonemizer.phonemize(text, lang)]


@pytest.mark.parametrize("pause", [False, True])
@pytest.mark.parametrize("text, expected", [
    ("Paul — mon frère — arrive.", "PAUL; MON FRÈRE; ARRIVE."),
    ("Paul – mon frère – arrive.", "PAUL; MON FRÈRE; ARRIVE."),
    ("Paul\u00a0— mon frère\u202f— arrive.", "PAUL; MON FRÈRE; ARRIVE."),
    ("– lait\n– œufs\n– pain", "LAIT; ŒUFS; PAIN"),
    # a mark beside the dash wins, once
    ("Oui, — dit-il.", "OUI, DIT-IL."),
    ("Bon… — dit-il.", "BON; DIT-IL."),
    ("Paul — , dit-il.", "PAUL, DIT-IL."),
    ("Paul — mon frère — ?", "PAUL; MON FRÈRE?"),
    ("« Oui » — dit-il.", "OUI; DIT-IL."),
    # the dash that opens a line of dialogue, and one with no word after it
    ("— Oui, dit-il.", "OUI, DIT-IL."),
    ("Paul —", "PAUL"),
    # a dash before a number that is no range
    ("En 1995 – Paul est né.", "EN 1995; PAUL EST NÉ."),
    ("Il a 3 ans – 20 kilos.", "IL A 3 ANS; 20 KILOS."),
    ("– 10 €\n– 15 €", "10 €; 15 €"),
])
def test_a_spaced_dash_gives_a_symbol(text, expected, pause):
    assert read(text, pause=pause) == [expected]


@pytest.mark.parametrize("text, expected", [
    ("Paul (mon frère) arrive.", "PAUL MON FRÈRE ARRIVE."),
    ("Je pense… que oui.", "JE PENSE QUE OUI."),
    ("Je pense que oui…", "JE PENSE QUE OUI"),
    ("- lait\n- œufs", "LAIT ŒUFS"),
    ("• lait\n• œufs", "LAIT ŒUFS"),
    ("The door -- open.", "THE DOOR OPEN."),
    ("Paul - mon frère.", "PAUL MON FRÈRE."),
    ("The door—open.", "THE DOOR OPEN."),
    ("The door— open.", "THE DOOR OPEN."),
])
def test_the_other_marks_give_no_symbol_by_default(text, expected):
    assert read(text) == [expected]


def test_a_text_with_no_spaced_dash_gives_its_clauses_by_default():
    corpus = Path(__file__).with_name("differential") / "corpus.tsv"
    texts = [line.split("\t")[1] for line in corpus.read_text(encoding="utf-8").splitlines()
             if line.count("\t") and not re.search(r"\s[\u2012-\u2015]+\s", line.split("\t")[1])]
    assert len(texts) > 500
    assert [split_phrases(text) for text in texts] == [split_clauses(text) for text in texts]


@pytest.mark.parametrize("pause", [False, True])
@pytest.mark.parametrize("text, expected", [
    ("(Rien.)", "RIEN."),
    ("(Really?)", "REALLY?"),
    ("[Applause.]", "APPLAUSE."),
    ("(Enfin\u202f!)", "ENFIN!"),
    ("(Rien.) ]", "RIEN."),
    ("(« Il est là. »)", "IL EST LÀ."),
    ("(Il est là…)", "IL EST LÀ."),
])
def test_a_sentence_in_brackets_keeps_its_final_mark(text, expected, pause):
    if "…" in text and not pause:
        expected = expected.rstrip(".")
    assert read(text, pause=pause) == [expected]


@pytest.mark.parametrize("pause, expected", [(False, "HE SAID NO!"), (True, "HE SAID, NO!")])
def test_a_bracket_at_the_end_keeps_the_final_mark(pause, expected):
    assert read("He said (no!)", pause=pause) == [expected]
    assert read("Il dort. (Enfin !)", pause=pause) == ["IL DORT.", "ENFIN!"]


@pytest.mark.parametrize("text, expected", [
    # a dash: em, en, hyphen, doubled hyphen, with or without spaces
    ("Paul — mon frère — arrive.", "PAUL; MON FRÈRE; ARRIVE."),
    ("Paul – mon frère – arrive.", "PAUL; MON FRÈRE; ARRIVE."),
    ("Paul - mon frère - arrive.", "PAUL; MON FRÈRE; ARRIVE."),
    ("The door—open—creaked.", "THE DOOR; OPEN; CREAKED."),
    ("The door -- open.", "THE DOOR; OPEN."),
    # an ellipsis
    ("Je pense… que oui.", "JE PENSE; QUE OUI."),
    ("Je pense que oui…", "JE PENSE QUE OUI."),
    ("Je pense que oui...", "JE PENSE QUE OUI."),
    ("Vraiment… ?", "VRAIMENT?"),
    ("Wait…maybe", "WAIT; MAYBE"),
    ("Wait...maybe", "WAIT; MAYBE"),
    ("Wait …maybe", "WAIT; MAYBE"),
    ("Wait ...maybe", "WAIT; MAYBE"),
    ("Paul »…maybe", "PAUL; MAYBE"),
    # a clause mark glued to the ellipsis is the break, as with a space after it
    ("Wait …,maybe", "WAIT, MAYBE"),
    ("Wait …?maybe", "WAIT? MAYBE"),
    ("Wait ...,maybe", "WAIT, MAYBE"),
    ("Wait…!maybe", "WAIT! MAYBE"),
    ("Wait …?", "WAIT?"),
    ("…maybe", "MAYBE"),
    ("Wait, …", "WAIT, "),
    # brackets
    ("Paul (mon frère) arrive.", "PAUL, MON FRÈRE, ARRIVE."),
    ("Paul [mon frère] arrive.", "PAUL, MON FRÈRE, ARRIVE."),
    ("Il arrive (demain).", "IL ARRIVE, DEMAIN."),
    ("(Demain) il arrive.", "DEMAIN, IL ARRIVE."),
    ("Tu viens (Paul) ?", "TU VIENS, PAUL?"),
    ('Paul "(mon frère)" arrive.', "PAUL, MON FRÈRE, ARRIVE."),
    # a symbol that the backend reads stays between its brackets
    ("Press (+) now.", "PRESS, +, NOW."),
    # a written clause mark beside one of these wins, once
    ("Paul (mon frère), arrive.", "PAUL, MON FRÈRE, ARRIVE."),
    ("Oui, — dit-il.", "OUI, DIT-IL."),
    # French spacing: a no-break or narrow no-break space before the mark
    ("Tu viens\u202f? ", "TU VIENS?"),
    ("Oui\u00a0; non\u202f!", "OUI; NON!"),
    ("Il dit\u00a0: «\u00a0oui\u00a0».", "IL DIT: OUI."),
    # list items with a bullet
    ("- lait\n- œufs\n- pain", "LAIT; ŒUFS; PAIN"),
    ("• lait\n• œufs", "LAIT; ŒUFS"),
    ("• 1\n• 2", "1; 2"),
])
def test_a_phrase_mark_gives_a_symbol(text, expected):
    assert read(text, pause=True) == [expected]


@pytest.mark.parametrize("pause", [False, True])
@pytest.mark.parametrize("text, expected", [
    ("Un porte-monnaie, dit-il.", "UN PORTE-MONNAIE, DIT-IL."),
    ("ami(e)s", "AMI E S"),
    ("Le client(e) arrive.", "LE CLIENT E ARRIVE."),
    ("Lisboa–Porto", "LISBOA PORTO"),
    # the accent as a combining mark is part of the word
    ("Le cafe\u0301(e) ferme.", "LE CAFE\u0301 E FERME."),
])
def test_a_mark_inside_a_word_is_no_break(text, expected, pause):
    assert read(text, pause=pause) == [expected]


@pytest.mark.parametrize("text, expected", [
    ("Run pip install --upgrade pip now.", "RUN PIP INSTALL UPGRADE PIP NOW."),
    ("Use (--upgrade) now.", "USE, UPGRADE, NOW."),
    ("Use the -v flag.", "USE THE V FLAG."),
])
def test_the_hyphens_of_a_command_option_are_no_break(text, expected):
    assert read(text, pause=True) == [expected]


@pytest.mark.parametrize("text", ["10… 20", "10 … 20", "10... 20"])
def test_an_ellipsis_with_a_space_between_two_numbers_is_a_pause(text):
    # "10...20" is a range, and "10… 20" is a speaker who hesitates.
    assert [mark for _, mark in split_phrases(text, all_marks=True)] == [";", None]


@pytest.mark.parametrize("text", ["cd ../docs", "a/../b", "cd ..\\docs", 'cd "../docs"', "cd '..\\docs'", ".../docs"])
def test_the_dots_of_a_path_are_no_break(text):
    assert split_phrases(text, all_marks=True) == [(text, None)]


@pytest.mark.parametrize("text", ["10-20", "10–20", "1990 – 1995", "10 - 5", "10—20", "1990" + " " * 9 + "– 1995", "10…20", "10...20",
                                  "$5 - $10", "$5 – $10", "10 € - 15 €", "10 € – 15 €", "9 h - 18 h", "9h – 18h",
                                  "9 h 30 – 18 h", "5 % – 10 %", "10 °C – 15 °C", "50 km/h – 80 km/h"])
@pytest.mark.parametrize("all_marks", [False, True])
def test_a_dash_between_two_numbers_is_no_break(text, all_marks):
    assert split_phrases(text, all_marks) == [(text, None)]


@pytest.mark.parametrize("text, expected", [
    ("Paul — mon frère — arrive (enfin)…", ["PAUL MON FRÈRE ARRIVE ENFIN"]),
    ("- lait\n- œufs", ["LAIT ŒUFS"]),
    ("Je pense… que oui.", ["JE PENSE QUE OUI"]),
])
def test_a_voice_without_punctuation_reads_as_before(text, expected):
    assert read(text, keep=False, pause=True) == expected


def test_a_backend_that_reads_the_marks_gets_the_same_clauses_as_before():
    assert read("Paul — mon frère, arrive…", Owner, pause=True) == ["PAUL — MON FRÈRE, ARRIVE…"]


@pytest.mark.parametrize("backend", [Phonemizer.GRAPHEMES, Phonemizer.UNICODE])
def test_a_text_backend_does_not_change(backend):
    text = "paul — mon frère (enfin) arrive"
    kept = get_phonemizer(backend, keep_punctuation=True, pause_at_all_marks=True)
    plain = get_phonemizer(backend)
    assert kept.phonemize_to_list(text, "fr") == plain.phonemize_to_list(text, "fr")


def test_the_factory_sets_the_switch():
    assert get_phonemizer(Phonemizer.UNICODE).pause_at_all_marks is False
    assert get_phonemizer(Phonemizer.UNICODE, pause_at_all_marks=True).pause_at_all_marks is True


def test_the_frontend_reads_the_switch_of_its_configuration():
    backend = Upper()
    frontend = TextFrontend(FrontendConfig("fr", keep_punctuation=True, pause_at_all_marks=True), backend)
    assert "".join(frontend.phonemize_flat("Paul (mon frère) arrive.")) == "PAUL, MON FRÈRE, ARRIVE."
    assert backend.pause_at_all_marks is False
    frontend = TextFrontend(FrontendConfig("fr", keep_punctuation=True), backend)
    assert "".join(frontend.phonemize_flat("Paul (mon frère) arrive.")) == "PAUL MON FRÈRE ARRIVE."


def test_the_switch_is_part_of_the_revision_when_it_changes_the_symbols():
    def revision(**config):
        return TextFrontend(FrontendConfig("fr", Phonemizer.UNICODE, **config)).identity().revision

    assert revision(keep_punctuation=True, pause_at_all_marks=True) == (
        revision(keep_punctuation=True) + ";pause_at_all_marks")
    assert revision(pause_at_all_marks=True) == revision()


def chunks(text, chunk, keep=True, pause=True):
    frontend = TextFrontend(FrontendConfig("en", keep_punctuation=keep, pause_at_all_marks=pause), Upper())
    return ["".join(phonemes) for phonemes in frontend.phonemize(text, Stages(chunk=chunk))]


@pytest.mark.parametrize("chunk", [Chunk.SENTENCE, Chunk.CLAUSE])
@pytest.mark.parametrize("text, expected", [
    ("Hello… [[world]]", "HELLO; world"),
    ("Hello — [[world]]", "HELLO; world"),
    ("Hello, you… [[world]] again.", "HELLO, YOU; world AGAIN."),
    # a bracket or an ellipsis before the block pauses as it does before a word
    ("Press (+) [[world]]", "PRESS, +, world"),
    ("Hello … [[world]]", "HELLO; world"),
    # and a bracket that closes inside a word does not
    ("The client(e) [[world]]", "THE CLIENT E world"),
    ("The cafe\u0301(e) [[world]]", "THE CAFE\u0301 E world"),
    # the sentence ends before the block
    ("Hello. [[world]]", "HELLO.world"),
    ("One, two…\n\n[[world]]", "ONE, TWO. world"),
])
def test_a_sentence_that_goes_on_in_a_block_keeps_its_pause(text, expected, chunk):
    assert "".join(chunks(text, chunk)) == expected


@pytest.mark.parametrize("chunk", [Chunk.SENTENCE, Chunk.CLAUSE])
@pytest.mark.parametrize("text, expected", [
    ("Hello — [[world]]", "HELLO; world"),
    ("Hello, you — [[world]] — again.", "HELLO, YOU; world; AGAIN."),
    ("Hello… [[world]]", "HELLO world"),
    ("Hello (you) [[world]]", "HELLO YOU world"),
])
def test_only_a_dash_before_a_block_pauses_by_default(text, expected, chunk):
    assert "".join(chunks(text, chunk, pause=False)) == expected


def test_clauses_with_no_word_cost_linear_time():
    start = time.perf_counter()
    assert chunks("; " * 20000 + "word", Chunk.CLAUSE, keep=False) == ["WORD"]
    assert time.perf_counter() - start < 10


@pytest.mark.parametrize("text, pause", [
    ("Paul — mon frère — arrive (enfin) demain, dit-il…", False),
    ("Bon… — dit-il, — allons-y.", False),
    ("Paul — mon frère — arrive (enfin) demain, dit-il…", True),
    ("Bon… — dit-il, — allons-y.", True),
    ("- lait\n- œufs\n- pain", True),
    ("Bon… on y va ? Oui (vite) !", True),
])
def test_clause_chunks_give_the_symbols_of_the_sentence(text, pause):
    assert "".join(chunks(text, Chunk.CLAUSE, pause=pause)) == "".join(chunks(text, Chunk.SENTENCE, pause=pause))


@pytest.mark.parametrize("unit", ["a — ", "(", ") ", "- ", "… ", "—", "-- a", " -", " –", "1 – ", "1 € – "])
@pytest.mark.parametrize("all_marks", [False, True])
def test_many_marks_split_in_linear_time(unit, all_marks):
    code = f"from scriptconv.phonemizers.phrases import split_phrases\nsplit_phrases({unit!r} * 200_000, {all_marks})"
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)
