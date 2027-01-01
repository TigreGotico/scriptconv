"""The marks besides clause marks where a speaker pauses: dashes, ellipses, brackets and list bullets."""
import re
import unicodedata
from typing import List, Optional, Set, Tuple

from scriptconv.phonemizers.marks import (
    CLAUSE_PUNCTUATION,
    _DASH_RUN,
    _PAUSE_PUNCTUATION,
    _TRAILING_PUNCTUATION,
    clause_breaks,
)

# The marks besides those of _CLAUSE_BREAK where a speaker pauses: a dash or bullet with whitespace on both sides, an
# em dash or a doubled hyphen anywhere, an ellipsis right before the next word ("Wait…maybe", "Wait …maybe") with the
# clause marks glued to it ("Wait …?maybe"), and a round or square bracket at the edge of a word. A bracket or hyphen
# inside a word ("ami(e)s", "porte-monnaie") and an en dash between two words ("Lisboa–Porto") are none, and neither is
# a dash or a glued ellipsis between two digits, a range or a minus, nor the dots of a path ("cd ../x", also in
# quotes). The lookbehinds have one character and the runs are possessive, so the search takes linear time.
_PHRASE_BREAK = re.compile(
    r"(?<=\s)[\-\u2010-\u2015\u2022\u2023\u25aa\u25e6]++(?=\s)"
    r"|(?:[\u2014\u2015]|(?<!-)--)[\-\u2014\u2015]*+"
    r"|(?:(?<![\s.\u2026/\\])\.\.|(?<=\s)\.\.\.|(?<![.\u2026])\u2026)[.\u2026]*+(?![/\\])"
    r"(?:[,:;!?|\u060c\u061b\u061f]++(?=\S)|(?=\S))"
    r"|(?P<bracket>[(\[](?=\S)|(?<=\S)[)\]](?!\w))")
_OPENING_OR_CLOSING_BRACKETS = frozenset("()[]")
_BRACKET = re.compile(r"[()\[\]]")
_BULLETS = frozenset("\u2022\u2023\u25aa\u25e6")


def _is_read(text: str) -> bool:
    """Whether *text* holds a character that :meth:`BasePhonemizer.remove_punctuation` gives to the backend.

    A letter or digit is one, and so is a symbol such as ``+`` or ``€``.
    """
    return any(unicodedata.category(char)[0] in "LNS" for char in text)


def _ends_in_word(sentence: str, end: int) -> bool:
    """Whether a letter, a digit or ``_`` stands right before *end*, with any combining marks on it."""
    end -= 1
    while end >= 0 and unicodedata.category(sentence[end])[0] == "M":
        end -= 1
    return end >= 0 and (sentence[end].isalnum() or sentence[end] == "_")


def _closes_inside_word(sentence: str) -> Set[int]:
    """Where a bracket closes one that opens inside a word, as in ``client(e)``: it belongs to that word."""
    closers = set()
    glued: List[bool] = []
    for match in _BRACKET.finditer(sentence):
        index = match.start()
        if match.group() in "([":
            glued.append(_ends_in_word(sentence, index))
        elif glued and glued.pop():
            closers.add(index)
    return closers


def _between_digits(sentence: str, start: int, end: int) -> bool:
    """Whether the characters next to the span, past any whitespace, are two digits."""
    start -= 1
    while start >= 0 and sentence[start].isspace():
        start -= 1
    while end < len(sentence) and sentence[end].isspace():
        end += 1
    return start >= 0 and end < len(sentence) and sentence[start].isdigit() and sentence[end].isdigit()


def _phrase_spans(sentence: str) -> List[Tuple[int, int]]:
    """The spans of :data:`_PHRASE_BREAK` in *sentence* that are breaks.

    A dash between two digits is none, nor is an ellipsis glued to both, nor a bracket
    that closes one inside a word. A bullet before a digit starts a list item.
    """
    inside_word = _closes_inside_word(sentence)
    spans = []
    for match in _PHRASE_BREAK.finditer(sentence):
        start, end = match.span()
        if match.group("bracket"):
            if start in inside_word or sentence[start] in "([" and _ends_in_word(sentence, start):
                continue
        elif _BULLETS.isdisjoint(match.group()) and _between_digits(sentence, start, end):
            continue
        spans.append((start, end))
    return spans


def phrase_breaks(sentence: str) -> Tuple[List[Tuple[int, int]], int]:
    """The spans of the breaks between two phrases of *sentence*, and where the marks after its last word start.

    The breaks are those of :func:`clause_breaks` and the dashes, bullets and
    brackets of :data:`_PHRASE_BREAK`. Marks with nothing to read between them
    are one break, as ``) —`` or the ``… ?`` of French spacing. The ``+`` of
    ``(+)`` is read, so its brackets are two breaks.
    """
    clauses = clause_breaks(sentence)
    # a break of clause_breaks holds the whole run of marks, so a phrase mark inside it is part of that break
    inside = {index for start, end in clauses for index in range(start, end)}
    spans: List[Tuple[int, int]] = []
    for start, end in sorted(clauses + [span for span in _phrase_spans(sentence) if span[0] not in inside]):
        if spans and not _is_read(sentence[spans[-1][1]:start]):
            spans[-1] = (spans[-1][0], end)
        else:
            spans.append((start, end))
    if spans and not _is_read(sentence[spans[-1][1]:]):
        return spans[:-1], spans[-1][0]
    trailing = _TRAILING_PUNCTUATION.search(sentence)
    return spans, trailing.start() if trailing else len(sentence)


def _phrase_mark(marks: str, final: bool) -> Optional[str]:
    """The symbol that a voice reads for the run *marks* after a phrase, *final* after the last one of a sentence.

    A ``?`` or ``!`` wins, then a written clause mark. An ellipsis or a dash
    reads as ``;``, as espeak-ng and Piper read a dash, and a bracket as
    ``,``. After the last phrase, an ellipsis with no written pause beside it
    ends the sentence with ``.``, and a dash or bracket gives no symbol.
    """
    symbols = [CLAUSE_PUNCTUATION[char] for char in marks if char in CLAUSE_PUNCTUATION]
    for symbol in symbols:
        if symbol in ("?", "!"):
            return symbol
    ellipsis = ".." in marks or "\u2026" in marks
    pause = next((symbol for symbol in symbols if symbol in _PAUSE_PUNCTUATION), None)
    if final:
        return (pause or ".") if ellipsis else next(iter(symbols), None)
    if pause:
        return pause
    if ellipsis or any(char in _DASH_RUN or char in _BULLETS for char in marks):
        return ";"
    if any(char in _OPENING_OR_CLOSING_BRACKETS for char in marks):
        return ","
    return next(iter(symbols), None)


def split_phrases(sentence: str) -> List[Tuple[str, Optional[str]]]:
    """Split one sentence into ``(phrase, mark)`` pairs at each place where a speaker pauses.

    As :func:`split_clauses`, with a break also at a dash, a bullet and a
    bracket, and with a symbol for each of them and for an ellipsis
    (:func:`_phrase_mark`). The phrase text keeps the marks inside it.
    """
    breaks, tail = phrase_breaks(sentence)
    phrases: List[Tuple[str, Optional[str]]] = []
    start = 0
    for begin, end in breaks:
        phrases.append((sentence[start:begin], _phrase_mark(sentence[begin:end], final=False)))
        start = end
    phrases.append((sentence[start:], _phrase_mark(sentence[tail:], final=True)))
    return phrases
