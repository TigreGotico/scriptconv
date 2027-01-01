"""A dash, an ellipsis, a bracket and a list bullet reach a voice as a clause symbol.

Before, a keep_punctuation voice read "Paul — mon frère — arrive (enfin)…" as one run of words with no pause, and a
sentence that ended in "..." had no end mark. The marks inside a word or a number stay no break.
"""
import subprocess
import sys
import time

import pytest

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers import get_phonemizer
from scriptconv.phonemizers.base import BasePhonemizer
from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.phrases import split_phrases


class Upper(BasePhonemizer):
    """The words in capitals, with the punctuation that reaches the backend."""

    def phonemize_string(self, text, lang):
        return " ".join(text.upper().split())


class Owner(Upper):
    """A backend that reads the marks with its own rules."""

    owned_stages = frozenset({"normalize"})


class Writer(Upper):
    """An engine that writes the marks of the text in its output, as misaki does."""

    writes_marks = True


def read(text, cls=Upper, keep=True, lang="fr"):
    phonemizer = cls()
    phonemizer.keep_punctuation = keep
    return ["".join(sentence) for sentence in phonemizer.phonemize(text, lang)]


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
    assert read(text) == [expected]


@pytest.mark.parametrize("text, expected", [
    ("Un porte-monnaie, dit-il.", "UN PORTE-MONNAIE, DIT-IL."),
    ("ami(e)s", "AMI E S"),
    ("Le client(e) arrive.", "LE CLIENT E ARRIVE."),
    ("Lisboa–Porto", "LISBOA PORTO"),
    # the accent as a combining mark is part of the word
    ("Le cafe\u0301(e) ferme.", "LE CAFE\u0301 E FERME."),
])
def test_a_mark_inside_a_word_is_no_break(text, expected):
    assert read(text) == [expected]


@pytest.mark.parametrize("text", ["10… 20", "10 … 20", "10... 20"])
def test_an_ellipsis_with_a_space_between_two_numbers_is_a_pause(text):
    # "10...20" is a range, and "10… 20" is a speaker who hesitates.
    assert [mark for _, mark in split_phrases(text)] == [";", None]


@pytest.mark.parametrize("text", ["cd ../docs", "a/../b", "cd ..\\docs", 'cd "../docs"', "cd '..\\docs'", ".../docs"])
def test_the_dots_of_a_path_are_no_break(text):
    assert split_phrases(text) == [(text, None)]


@pytest.mark.parametrize("text", ["10-20", "10–20", "1990 – 1995", "10 - 5", "10—20", "1990" + " " * 9 + "– 1995", "10…20", "10...20"])
def test_a_dash_between_two_numbers_is_no_break(text):
    assert split_phrases(text) == [(text, None)]


@pytest.mark.parametrize("text, expected", [
    ("Paul — mon frère — arrive (enfin)…", ["PAUL MON FRÈRE ARRIVE ENFIN"]),
    ("- lait\n- œufs", ["LAIT ŒUFS"]),
    ("Je pense… que oui.", ["JE PENSE QUE OUI"]),
])
def test_a_voice_without_punctuation_reads_as_before(text, expected):
    assert read(text, keep=False) == expected


def test_a_backend_that_reads_the_marks_gets_the_same_clauses_as_before():
    assert read("Paul — mon frère, arrive…", Owner) == ["PAUL — MON FRÈRE, ARRIVE…"]


@pytest.mark.parametrize("backend", [Phonemizer.GRAPHEMES, Phonemizer.UNICODE])
def test_a_text_backend_does_not_change(backend):
    text = "paul — mon frère (enfin) arrive"
    kept, plain = get_phonemizer(backend, keep_punctuation=True), get_phonemizer(backend)
    assert kept.phonemize_to_list(text, "fr") == plain.phonemize_to_list(text, "fr")


def chunks(text, chunk, keep=True):
    frontend = TextFrontend(FrontendConfig("en", keep_punctuation=keep), Upper())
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


def test_clauses_with_no_word_cost_linear_time():
    start = time.perf_counter()
    assert chunks("; " * 20000 + "word", Chunk.CLAUSE, keep=False) == ["WORD"]
    assert time.perf_counter() - start < 10


class TestAnEngineThatWritesTheMarks:
    def test_it_reads_the_whole_sentence_and_keeps_its_brackets(self):
        assert read("Paul (my brother) arrives — well, tomorrow… maybe.", Writer) == [
            "PAUL (MY BROTHER) ARRIVES — WELL, TOMORROW… MAYBE."]

    def test_without_punctuation_it_reads_as_any_backend(self):
        assert read("Paul (my brother), arrives.", Writer, keep=False) == ["PAUL MY BROTHER ARRIVES"]

    def test_the_written_end_mark_ends_the_sentence(self):
        phonemizer = Writer()
        phonemizer.keep_punctuation = True
        assert "".join(phonemizer.phonemize_to_list("One. Two! Three", "en")) == "ONE.TWO!THREE"


@pytest.mark.parametrize("text", [
    "Paul — mon frère — arrive (enfin) demain, dit-il…",
    "- lait\n- œufs\n- pain",
    "Bon… on y va ? Oui (vite) !",
])
def test_clause_chunks_give_the_symbols_of_the_sentence(text):
    frontend = TextFrontend(FrontendConfig("fr", Phonemizer.UNICODE, keep_punctuation=True))
    frontend.backend = Upper()
    frontend.backend.keep_punctuation = True
    flat = ["".join(s for piece in frontend.phonemize(text, Stages(chunk=chunk)) for s in piece)
            for chunk in ("sentence", "clause")]
    assert flat[0] == flat[1]


@pytest.mark.parametrize("unit", ["a — ", "(", ") ", "- ", "… ", "—", "-- a", " -"])
def test_many_marks_split_in_linear_time(unit):
    code = f"from scriptconv.phonemizers.phrases import split_phrases\nsplit_phrases({unit!r} * 200_000)"
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)
