"""The clause marks and what they do to a text: where a clause ends and how sentences join."""
import functools
import re
import unicodedata
from typing import Callable, Iterable, List, Optional, Tuple

# list of (substring, terminator, end_of_sentence) tuples.
TextChunks = List[Tuple[str, str, bool]]
# list of (phonemes, terminator, end_of_sentence) tuples.
RawPhonemizedChunks = List[Tuple[str, str, bool]]

PhonemizedChunks = list[list[str]]

# Clause punctuation kept by ``keep_punctuation``, mapped to the symbol a voice
# is trained on: the six clause types Piper appends after each espeak-ng clause
# (piper-phonemize ``src/phonemize.cpp``). A comma, colon and semicolon take a
# space after them. The Arabic-script marks map onto the same symbols.
CLAUSE_PUNCTUATION = {".": ".", "?": "?", "!": "!", ",": ",", ":": ":", ";": ";",
                      "\u060c": ",", "\u061b": ";", "\u061f": "?"}
_PAUSE_PUNCTUATION = {",", ":", ";"}
_CLAUSE_TOKENS = frozenset(CLAUSE_PUNCTUATION.values())
# Symbols that a normaliser reads as a word, so no mark of the word before them.
_SYMBOL_WORDS = frozenset("%‰&§@#*/\\¶")
# A mark read as "!" or "?" between two letters is no clause break, but it separates two words.
_SEPARATING_MARKS = frozenset(mark for mark, symbol in CLAUSE_PUNCTUATION.items()
                              if symbol in ("!", "?"))
# A clause mark that ends a clause between two letters, as in "yes,no". The
# ":" is not one: in Finnish and Swedish it joins an ending to a word ("EU:n").
_JOINED_CLAUSE_MARKS = frozenset(",;\u060c\u061b")
# A mark that ends a word when it stands glued between two letters, as in "either/or".
# Not ":", which joins an ending to a word in Finnish and Swedish ("EU:n") and
# stands for a visarga in Bengali.
_WORD_BREAK_MARKS = frozenset('/()[]\u2026"\u201c\u201d\u201e\u00ab\u00bb')
_JOINERS = "\u200c\u200d"
_JOINED_CLAUSE_MARK = re.compile("[,;\u060c\u061b]")
# The Unicode hyphens. Between two letters each one is read as "-".
_HYPHENS = frozenset("-\u058a\u05be\u2010\u2011\ufe63\uff0d")
# The dashes. Between two words, as in "Lisboa–Porto", a dash separates them.
_DASHES = frozenset("\u2012\u2013\u2014\u2015\u2e3a\u2e3b\ufe31\ufe32\ufe58")
# Every hyphen and dash. A run of two or more between words is one dash.
_DASH_RUN = _HYPHENS | _DASHES
# What ends the word before an inline phoneme part, besides whitespace.
_ENDS_WORD = _WORD_BREAK_MARKS | _DASH_RUN | _SEPARATING_MARKS | _JOINED_CLAUSE_MARKS


def _is_closing_mark(char: str) -> bool:
    """Whether *char* closes a word: ``|`` or category Po, Pe or Pf, but no symbol word."""
    return char == "|" or char not in _SYMBOL_WORDS and unicodedata.category(char) in ("Po", "Pe", "Pf")


# A clause ends at punctuation followed by whitespace, as in espeak-ng, so the
# "," in "10,4" or the ":" in "16:30" never splits. A lone "." is left to the
# sentence tokenizer, which knows abbreviations. An ellipsis or "|" ends a
# clause with no symbol. A match starts only where a run of marks starts and
# must reach whitespace, so the split takes linear time. Group 1 is the break:
# the first clause-ending mark of the run through the end of the run.
_CLAUSE_BREAK = re.compile(
    r"(?<![^\w\s])(?=[^\w\s]*+\s)[^\w\s]*?((?:\.\.|\u2026|[,:;!?|\u060c\u061b\u061f])[^\w\s]*+)")
# Starts only where a run of marks starts, so a long run is read once. Up to three closing quotes or brackets can
# follow with a space before each, as French writes them: "« Il est là. »".
_TRAILING_PUNCTUATION = re.compile(r"(?<![^\w\s])[^\w\s]++(?:\s++[\u00bb\u203a\u201d\u2019)\]]++){0,3}+\s*+$")
# A run of letters and digits, which ``remove_punctuation`` keeps, or one other character.
_WORD_OR_MARK = re.compile(r"(?P<word>[^\W_]+)|(?P<mark>[\W_])", re.DOTALL)
# One or more blank lines: a paragraph break.
_PARAGRAPH_BREAK = re.compile(r"(\n(?:[^\S\n]*\n)+)")
_WHITESPACE = re.compile(r"\s")
_SPACES = re.compile(r"\s*")
# The text before the first letter or digit: whitespace and marks.
_WORDLESS_START = re.compile(r"[\W_]*")


def join_sentences(sentences: Iterable[List[str]], keep_punctuation: bool = True) -> List[str]:
    """Per-sentence phonemes joined into one flat training stream, as Piper flattens them.

    A sentence that ends in a clause symbol (with *keep_punctuation*) or in a
    space joins the next one directly; any other sentence takes one space
    before the next. No sentence starts with a space. This function does not
    see the text, so it adds the space even where the text writes none, as
    after Chinese ``。``; :meth:`~scriptconv.phonemizers.base.BasePhonemizer.phonemize_to_list` reads the
    text and does not. A phoneme written with a clause symbol's character,
    such as ``":"`` for vowel length, counts as that symbol here.
    """
    return _join((sentence, keep_punctuation and bool(sentence)
                  and sentence[-1] in _CLAUSE_TOKENS, True) for sentence in sentences)


def _join(sentences: Iterable[Tuple[List[str], bool, bool]]) -> List[str]:
    """``(phonemes, ends_in_token, spaced)`` sentences joined by the rule of :func:`join_sentences`.

    *spaced* tells whether the text writes whitespace before the sentence; without it no space is added.
    """
    phonemes: List[str] = []
    joins = True
    for sentence, ends_in_token, spaced in sentences:
        if not sentence:
            continue
        if spaced and not joins:
            phonemes.append(" ")
        phonemes.extend(sentence)
        joins = ends_in_token or sentence[-1] == " "
    return phonemes


def _clause_breaks_as_spaces(phonemes: str) -> str:
    """*phonemes* with each line break between clauses, as espeak-ng prints them, read as one space."""
    if "\n" not in phonemes:
        return phonemes
    return " ".join(line.strip() for line in phonemes.split("\n") if line.strip())


def _between_letters(text: str, index: int, is_letter: Callable[[str], bool] = str.isalpha) -> bool:
    """Whether the character at *index* of *text* stands between two letters.

    The letter before it may carry combining marks, such as a stress mark
    (U+0301), and a joiner or non-joiner (U+200C, U+200D) as in a Malayalam
    chillu or a Persian prefix. *is_letter* tells what counts as a letter:
    ``str.isalnum`` counts a digit too.
    """
    if not 0 < index < len(text) - 1 or not is_letter(text[index + 1]):
        return False
    return is_letter(text[_base_before(text, index)])


def _base_before(text: str, index: int) -> int:
    """The index of the character before *index*, past any combining marks and joiners."""
    letter = index - 1
    while letter > 0 and (text[letter] in _JOINERS or unicodedata.category(text[letter]).startswith("M")):
        letter -= 1
    return letter


def clause_breaks(sentence: str) -> List[Tuple[int, int]]:
    """The ``(start, end)`` spans of the clause breaks in *sentence*, in order.

    A break is a :data:`_CLAUSE_BREAK` match, or one of :data:`_JOINED_CLAUSE_MARKS`
    between two letters by the test of :func:`_between_letters`, as in "yes,no".
    """
    spans = [match.span(1) for match in _CLAUSE_BREAK.finditer(sentence)]
    joined = [(match.start(), match.end()) for match in _JOINED_CLAUSE_MARK.finditer(sentence)
              if _between_letters(sentence, match.start())]
    return sorted(spans + joined) if joined else spans


def _clause_mark(punctuation: str) -> Optional[str]:
    """The symbol a run of clause-final punctuation is kept as, if any."""
    if ".." in punctuation or "\u2026" in punctuation:
        return None
    for char in punctuation:
        if char in CLAUSE_PUNCTUATION:
            return CLAUSE_PUNCTUATION[char]
    return None


def split_clauses(sentence: str) -> List[Tuple[str, Optional[str]]]:
    """Split one sentence into ``(clause, mark)`` pairs.

    ``mark`` is the symbol from :data:`CLAUSE_PUNCTUATION` that ends the
    clause, or ``None`` when the clause ends without one (no punctuation, an
    ellipsis, ``|``). The clause text still carries its own punctuation.
    """
    clauses: List[Tuple[str, Optional[str]]] = []
    start = 0
    for begin, end in clause_breaks(sentence):
        clauses.append((sentence[start:begin], _clause_mark(sentence[begin:end])))
        start = end
    tail = sentence[start:]
    trailing = _TRAILING_PUNCTUATION.search(tail)
    clauses.append((tail, _clause_mark(trailing.group()) if trailing else None))
    return clauses


def clause_texts(sentence: str) -> List[str]:
    """*sentence* cut after each clause break of :func:`split_clauses`.

    Each clause keeps the marks that end it and the whitespace after them, so
    the backend reads the break as it reads it inside the sentence: ``|``
    and an ellipsis give no symbol, and the next clause starts at a word.
    """
    clauses = []
    start = 0
    for _, end in clause_breaks(sentence):
        end = _SPACES.match(sentence, end).end()
        clauses.append(sentence[start:end])
        start = end
    clauses.append(sentence[start:])
    return clauses


def with_gaps(text: str, chunks: List[str]) -> List[Tuple[str, str]]:
    """*text* as ``(gap, chunk)`` pairs, for *chunks* found in order in *text*.

    The gaps and chunks joined give *text* back.
    """
    pairs = []
    start = 0
    for chunk in chunks:
        found = text.find(chunk, start)
        pairs.append((text[start:found], chunk))
        start = found + len(chunk)
    if start < len(text):
        pairs.append((text[start:], ""))
    return pairs


def paragraphs(text: str) -> List[str]:
    """*text* cut at its blank-line breaks."""
    return _PARAGRAPH_BREAK.split(text)[::2]


@functools.lru_cache(maxsize=64)
def _chunk_splitter(delimiters: Tuple[str, ...]) -> "re.Pattern[str]":
    # ":" and ";" cut only before whitespace, so "16:30", "EU:n" and the Bengali
    # "নি:সন্দেহে" stay whole; a ";" between two letters cuts in BasePhonemizer.chunk_text
    alternatives = []
    for delimiter in delimiters:
        escaped = re.escape(delimiter)
        alternatives.append(f"{escaped}(?=\\s|$)" if delimiter in (":", ";")
                            else f"(?:(?<!\\d){escaped}|{escaped}(?!\\d))")
    return re.compile(f"({'|'.join(alternatives)})")
