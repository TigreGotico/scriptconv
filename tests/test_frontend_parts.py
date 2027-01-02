"""A text is a ``str`` or a sequence of parts: written text (``str``) and :class:`Phonemes`.

The sequence form and the ``[[...]]`` form of one text read the same.
"""
import dataclasses
from pathlib import Path

import pytest

from scriptconv.frontend import Chunk, FrontendConfig, Phonemes, Stages, TextFrontend, parts_of
from scriptconv.phonemizers.enums import Phonemizer

P = Phonemes

# text, and its parts written by hand; ``text=`` where the block is not "[[" + symbols + "]]"
CASES = [
    ("[[həˈloʊ]] and welcome.", [P("həˈloʊ"), " and welcome."]),
    ("Say hello to [[wɜːld]]", ["Say hello to ", P("wɜːld")]),
    ("[[ab]]", [P("ab")]),
    ("Go [[ab]] now.", ["Go ", P("ab"), " now."]),
    ("[[ab]] [[cd]] then go.", [P("ab"), " ", P("cd"), " then go."]),
    ("[[ab]][[cd]]", [P("ab"), P("cd")]),
    ("one [[ab]], [[cd]]; [[ef]]: end", ["one ", P("ab"), ", ", P("cd"), "; ", P("ef"), ": end"]),
    ("[[ab]]. Next one.", [P("ab"), ". Next one."]),
    ("[[ab]]? Yes! [[cd]]!", [P("ab"), "? Yes! ", P("cd"), "!"]),
    ("[[ab]] , go", [P("ab"), " , go"]),
    ("[[ab]]... and on", [P("ab"), "... and on"]),
    ("[[ab]]) ; go", [P("ab"), ") ; go"]),
    ('[[ab]] "Go" now', [P("ab"), ' "Go" now']),
    ('He said [[ab]]." Then left.', ["He said ", P("ab"), '." Then left.']),
    ('"[[ab]]" she said', ['"', P("ab"), '" she said']),
    ("([[ab]]) and (more)", ["(", P("ab"), ") and (more)"]),
    ("Dr. [[ab]] came.", ["Dr. ", P("ab"), " came."]),
    ("co-[[ab]]-op", ["co-", P("ab"), "-op"]),
    ("a,[[ab]]b", ["a,", P("ab"), "b"]),
    ("word[[ab]]word", ["word", P("ab"), "word"]),
    ("...[[ab]]...", ["...", P("ab"), "..."]),
    ("[[a.]] next", [P("a."), " next"]),
    ("[[a:]] [[b]]", [P("a:"), " ", P("b")]),
    ("[[]] empty block", [P("", text="[[]]"), " empty block"]),
    ("a [[  ]] b", ["a ", P("", text="[[  ]]"), " b"]),
    ("unclosed [[ab here", ["unclosed [[ab here"]),
    ("closed ]] only [[ab]] after", ["closed ]] only ", P("ab"), " after"]),
    ("[[a\nb]] across lines", ["[[a\nb]] across lines"]),
    ("[[ a b ]] spaced", [P("a b", text="[[ a b ]]"), " spaced"]),
    ("Before.\n\n[[ab]]\n\nAfter.", ["Before.\n\n", P("ab"), "\n\nAfter."]),
    ("x, [[ab]] [[cd]] , y", ["x, ", P("ab"), " ", P("cd"), " , y"]),
    ("The quick brown fox, [[ab]] jumps over; the lazy dog. Again [[cd]], and again.",
     ["The quick brown fox, ", P("ab"), " jumps over; the lazy dog. Again ", P("cd"), ", and again."]),
]
FRONTENDS = {
    "graphemes with marks": FrontendConfig("pt", Phonemizer.GRAPHEMES, keep_punctuation=True),
    "graphemes": FrontendConfig("pt", Phonemizer.GRAPHEMES),
    "unicode": FrontendConfig("en", Phonemizer.UNICODE),
}
CORPUS = Path(__file__).parent / "differential" / "corpus.tsv"


@pytest.fixture(scope="module", params=sorted(FRONTENDS))
def frontend(request):
    return TextFrontend(FRONTENDS[request.param])


def _written(part):
    return part if isinstance(part, str) else part.text


def _block_lines():
    """The block lines of the differential corpus that hold no escape."""
    rows = (line.split("\t") for line in CORPUS.read_text(encoding="utf-8").splitlines())
    return [row[1] for row in rows if len(row) == 3 and "block" in row[2].split(",") and "\\" not in row[1]]


def test_the_table_has_30_texts():
    assert len(CASES) >= 30 and len({text for text, _ in CASES}) == len(CASES)


def test_phonemes_holds_its_symbols_as_a_tuple():
    assert P("ab").symbols == ("a", "b")
    assert P(["oʊ", "k"]).symbols == ("oʊ", "k")
    assert P("").symbols == ()


def test_phonemes_with_equal_symbols_are_equal_whatever_their_text():
    assert P("ab") == P("ab", text="[[ ab ]]")
    assert P("ab") != P("ba")
    assert hash(P("ab")) == hash(P(["a", "b"], text="x"))
    assert P("ab").text is None


def test_phonemes_is_frozen():
    with pytest.raises(dataclasses.FrozenInstanceError):
        P("ab").symbols = ("c",)


@pytest.mark.parametrize("text,parts", CASES)
def test_parts_of_gives_the_text_and_the_blocks_in_order(text, parts):
    found = parts_of(text)
    assert found == parts
    assert [type(part) for part in found] == [type(part) for part in parts]


@pytest.mark.parametrize("text,parts", CASES)
def test_a_block_of_parts_of_holds_its_source_text(text, parts):
    assert [part.text for part in parts_of(text) if isinstance(part, P)] == [
        part.text or "[[" + "".join(part.symbols) + "]]" for part in parts if isinstance(part, P)]


def test_an_empty_string_is_no_symbol(frontend):
    assert P(["", "a", ""]).symbols == ("a",)
    assert P([""]) == P([])
    assert list(frontend.segments(["ab ", P([""]), " cd. ef"])) == list(frontend.segments("ab  cd. ef"))


def test_a_none_symbol_is_an_error():
    with pytest.raises(TypeError, match="a phoneme symbol is None"):
        P(["a", None])


def test_equal_blocks_of_a_text_are_one_object():
    first, second, other = parts_of("[[ab]] x [[ab]] y [[ ab ]]")[::2]
    assert first is second and other == first and other is not first and other.text == "[[ ab ]]"


def test_parts_of_has_no_empty_text_part():
    assert parts_of("") == []
    assert parts_of("plain words") == ["plain words"]
    assert all(part != "" for text, _ in CASES for part in parts_of(text))


def test_the_parts_of_every_block_line_of_the_corpus_join_to_the_line():
    lines = _block_lines()
    assert len(lines) >= 70
    for line in lines:
        assert "".join(_written(part) for part in parts_of(line)) == line


@pytest.mark.parametrize("chunk", list(Chunk))
@pytest.mark.parametrize("text,parts", CASES)
def test_the_parts_and_the_bracket_text_give_equal_segments(frontend, chunk, text, parts):
    stages = Stages(chunk=chunk)
    assert list(frontend.segments(parts, stages)) == list(frontend.segments(text, stages))
    assert list(frontend.segments(parts, stages, join_sentences=True)) == list(
        frontend.segments(text, stages, join_sentences=True))


@pytest.mark.parametrize("text,parts", CASES)
def test_the_parts_and_the_bracket_text_give_equal_phonemes(frontend, text, parts):
    assert frontend.phonemize(parts) == frontend.phonemize(text)
    assert list(frontend.phonemize_lazy(tuple(parts))) == list(frontend.phonemize_lazy(text))
    assert frontend.phonemize_flat(parts) == frontend.phonemize_flat(text)


def test_brackets_in_a_text_part_of_a_sequence_are_text(frontend):
    # the bracket form cuts after the block; the same characters as text make no block
    assert [segment.text for segment in frontend.segments("ab [[xy]] gato. ef.")] == ["ab [[xy]]", "gato.", "ef."]
    assert [segment.text for segment in frontend.segments(["ab [[xy]] gato. ef."])] == ["ab [[xy]] gato.", "ef."]


def test_text_parts_side_by_side_read_as_one_text(frontend):
    assert list(frontend.segments(["ab ", "cd. ", "ef."])) == list(frontend.segments("ab cd. ef."))
    assert frontend.phonemize_flat(["a", "b"]) == frontend.phonemize_flat("ab")


def test_phonemes_with_no_symbol_read_as_no_text(frontend):
    assert list(frontend.segments(["ab ", P(""), " cd"])) == list(frontend.segments("ab  cd"))
    assert list(frontend.segments([P("")])) == []


def test_a_symbol_of_several_characters_stays_one_symbol(frontend):
    assert frontend.phonemize_flat([P(["oʊ", "k"])]) == ["oʊ", "k"]
    assert frontend.phonemize_flat(["ab ", P(["tʃ"])])[-1] == "tʃ"


def test_a_phoneme_part_with_no_text_shows_its_symbols_in_brackets(frontend):
    assert [segment.text for segment in frontend.segments(["Olá ", P("ana"), "."])] == ["Olá [[ana]]."]
    assert [segment.text for segment in frontend.segments(["Olá ", P("ana", text="Ana"), "."])] == ["Olá Ana."]


@pytest.mark.parametrize("parts", [[1], ["ab", None], [b"ab"], [["ab"]]])
def test_a_part_that_is_no_text_and_no_phonemes_is_refused(frontend, parts):
    with pytest.raises(TypeError, match="a part is a str or Phonemes"):
        frontend.phonemize(parts)


def test_prepare_of_a_str_gives_a_str_with_its_blocks_as_written(frontend):
    upper = Stages(casing=str.upper)
    assert frontend.prepare("Ab [[xy]] Cd", upper) == "AB [[xy]] CD"
    assert frontend.prepare("a [[ ]] b", upper) == "A [[ ]] B"
    assert frontend.prepare("  ab  ", upper) == "  AB  "


def test_prepare_of_parts_gives_parts(frontend):
    upper = Stages(casing=str.upper)
    block, empty = P("xy"), P("")
    found = frontend.prepare(["Ab ", block, " Cd"], upper)
    assert found == ["AB ", block, " CD"] and found[1] is block
    assert frontend.prepare(["a ", empty, " b"], upper) == ["A ", empty, " B"]
    assert frontend.prepare(["ab ", "cd"], upper) == ["AB CD"]
    assert frontend.prepare([], upper) == []
