"""The marks besides the clause marks where a speaker pauses: dashes, ellipses, brackets and list bullets.

A dash with a space on both sides is a pause in each voice that keeps
punctuation. The other marks are one only when the caller asks for them
(:attr:`~scriptconv.phonemizers.base.BasePhonemizer.pause_at_all_marks`).
"""
import re
import unicodedata
from typing import List, Optional, Set, Tuple

from scriptconv.phonemizers.marks import (
    CLAUSE_PUNCTUATION,
    _DASH_RUN,
    _PAUSE_PUNCTUATION,
    _TRAILING_PUNCTUATION,
    _clause_mark,
    clause_breaks,
)

# A dash with whitespace on both sides, where espeak-ng ends a clause with the intonation of ";". A hyphen is none.
_SPACED_DASH = re.compile(r"(?<=\s)[\u2012-\u2015]++(?=\s)")
# The marks where a speaker can pause, besides those of ``_CLAUSE_BREAK``: a dash, hyphen or bullet with whitespace on
# both sides, an em dash or a doubled hyphen that is glued to a word, an ellipsis right before the next word
# ("Wait…maybe", "Wait …maybe") with the clause marks glued to it ("Wait …?maybe"), and a round or square bracket at
# the edge of a word. A bracket or hyphen inside a word ("ami(e)s", "porte-monnaie") and an en dash between two words
# ("Lisboa–Porto") are none. Neither are the "--" that starts a command option ("pip install --upgrade") and the dots
# of a path ("cd ../x", also in quotes). The lookbehinds have one character and the runs are possessive, so the search
# takes linear time.
_PHRASE_BREAK = re.compile(
    r"(?<=\s)[\-\u2010-\u2015\u2022\u2023\u25aa\u25e6]++(?=\s)"
    r"|(?:[\u2014\u2015]|(?<![\-\s(\[\"'`\u00ab\u2018\u201c])--)[\-\u2014\u2015]*+"
    r"|(?:(?<![\s.\u2026/\\])\.\.|(?<=\s)\.\.\.|(?<![.\u2026])\u2026)[.\u2026]*+(?![/\\])"
    r"(?:[,:;!?|\u060c\u061b\u061f]++(?=\S)|(?=\S))"
    r"|(?P<bracket>[(\[](?=\S)|(?<=\S)[)\]](?!\w))")
_OPENING_OR_CLOSING_BRACKETS = frozenset("()[]")
_BRACKET = re.compile(r"[()\[\]]")
_BULLETS = frozenset("\u2022\u2023\u25aa\u25e6")
# A number with the unit after it, as "18 h" or "15 €". A unit is short, so a search reads a bounded text.
_UNIT = r"(?:[^\S\n]?(?P<unit>[^\s\d,;:!?()\[\]\"\u00ab\u00bb]{1,12}))?"
_NUMBER_AFTER = re.compile(r"\d[\d.,:]*+" + _UNIT)
_NUMBER_BEFORE = re.compile(r"\d" + _UNIT + r"\Z")
_NUMBER_BEFORE_LENGTH = 16


def _is_read(text: str) -> bool:
    """Whether *text* holds a character that :meth:`BasePhonemizer.remove_punctuation` gives to the backend.

    A letter or digit is one, and so is a symbol such as ``+`` or ``€``.
    """
    return any(unicodedata.category(char)[0] in "LNS" for char in text)


def _read_end(sentence: str) -> int:
    """The index after the last character of *sentence* that the backend reads (:func:`_is_read`), or 0."""
    end = len(sentence)
    while end and not _is_read(sentence[end - 1]):
        end -= 1
    return end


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


def _joins_numbers(sentence: str, start: int, end: int) -> bool:
    """Whether the mark at ``sentence[start:end]`` stands between the two numbers of a range or a subtraction.

    The numbers can have a currency sign or the same unit: ``1990 – 1995``,
    ``$5 – $10``, ``10 € – 15 €``, ``9 h – 18 h``. A mark at the start of a
    line starts a list item, so it joins nothing.
    """
    before = start
    while before and sentence[before - 1].isspace():
        before -= 1
    if "\n" in sentence[before:start]:
        return False
    while end < len(sentence) and sentence[end].isspace():
        end += 1
    if end < len(sentence) and unicodedata.category(sentence[end]) == "Sc":
        end += 1
    after = _NUMBER_AFTER.match(sentence, end)
    number = after and _NUMBER_BEFORE.search(sentence[max(0, before - _NUMBER_BEFORE_LENGTH):before])
    if not number:
        return False
    unit = (number["unit"] or "").rstrip(".")
    return not any(char.isalpha() for char in unit) or unit == (after["unit"] or "").rstrip(".")


def _spaced_dashes(sentence: str) -> List[Tuple[int, int]]:
    """The spans of the dashes of *sentence* that stand between two phrases with whitespace on both sides."""
    dashes = [match.span() for match in _SPACED_DASH.finditer(sentence)]
    last = _read_end(sentence) if dashes else 0
    return [(start, end) for start, end in dashes if start < last and not _joins_numbers(sentence, start, end)]


def _phrase_spans(sentence: str) -> List[Tuple[int, int]]:
    """The spans of :data:`_PHRASE_BREAK` in *sentence* that are breaks.

    A dash between two numbers is none, nor is an ellipsis glued to both, nor a bracket
    that closes one inside a word. A bullet before a digit starts a list item.
    """
    inside_word = _closes_inside_word(sentence)
    spans = []
    for match in _PHRASE_BREAK.finditer(sentence):
        start, end = match.span()
        if match.group("bracket"):
            if start in inside_word or sentence[start] in "([" and _ends_in_word(sentence, start):
                continue
        elif _BULLETS.isdisjoint(match.group()) and _joins_numbers(sentence, start, end):
            continue
        spans.append((start, end))
    return spans


def _phrase_mark(marks: str, final: bool = False) -> Optional[str]:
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


def _phrase_breaks(sentence: str, all_marks: bool) -> List[Tuple[int, int, Optional[str]]]:
    """``(start, end, mark)`` of each break between two phrases of *sentence*, in order.

    The breaks are those of :func:`~scriptconv.phonemizers.marks.clause_breaks`
    and the spaced dashes, and with *all_marks* each mark of
    :data:`_PHRASE_BREAK`. A dash and the marks beside it, with nothing to read
    between them, are one break, as ``, —``. With *all_marks* so are any two
    marks, as ``) —`` or the ``… ?`` of French spacing. The ``+`` of ``(+)`` is
    read, so its brackets are two breaks.
    """
    clauses = clause_breaks(sentence)
    added = _phrase_spans(sentence) if all_marks else _spaced_dashes(sentence)
    # a break of clause_breaks holds the whole run of marks, so a phrase mark inside it is part of that break
    inside = {index for start, end in clauses for index in range(start, end)}
    joining = {span for span in added if span[0] not in inside}
    breaks: List[Tuple[int, int, bool]] = []
    for start, end in sorted(joining.union(clauses)):
        joins = all_marks or (start, end) in joining
        if breaks and (joins or breaks[-1][2]) and not _is_read(sentence[breaks[-1][1]:start]):
            breaks[-1] = (breaks[-1][0], end, True)
        else:
            breaks.append((start, end, joins))
    return [(start, end, (_phrase_mark if joins else _clause_mark)(sentence[start:end]))
            for start, end, joins in breaks]


def split_phrases(sentence: str, all_marks: bool = False) -> List[Tuple[str, Optional[str]]]:
    """Split one sentence into ``(phrase, mark)`` pairs at each place where a speaker pauses.

    As :func:`~scriptconv.phonemizers.marks.split_clauses`, with a break and a
    ``;`` also at a dash with a space on both sides. With *all_marks*, a
    bullet, a bracket, an ellipsis and the other dashes give a symbol too
    (:func:`_phrase_mark`). The phrase text keeps the marks inside it.
    """
    breaks = _phrase_breaks(sentence, all_marks)
    if all_marks:
        last = _read_end(sentence)
        breaks = [found for found in breaks if found[0] < last]
        # These marks start after the last word, and not at the last break: the "." of "(Rien.)" is one of them.
        final = _phrase_mark(sentence[last:], final=True)
    else:
        trailing = _TRAILING_PUNCTUATION.search(sentence, breaks[-1][1] if breaks else 0)
        final = _clause_mark(trailing.group()) if trailing else None
    starts = [0] + [end for _, end, _ in breaks]
    return ([(sentence[start:end], mark) for start, (end, _, mark) in zip(starts, breaks)]
            + [(sentence[starts[-1]:], final)])


def open_phrase(phrase: str, after: str = "", all_marks: bool = False) -> str:
    """*phrase*, which the text *after* follows in its sentence, as a backend must read it alone.

    A dash or an ellipsis pauses before the next phrase and not at the end of
    a sentence. A phrase read alone looks like a sentence, so its last marks
    become the symbol that they give inside the sentence. An empty *after*
    stands for a word that the caller reads itself.
    """
    marks = after[:next((index for index, char in enumerate(after) if _is_read(char)), len(after))]
    breaks = _phrase_breaks(f"{phrase}{marks}a", all_marks)
    if not breaks or _is_read(phrase[breaks[-1][1]:]):
        return phrase
    start, _, mark = breaks[-1]
    alone = next((symbol for text, symbol in reversed(split_phrases(phrase, all_marks)) if _is_read(text)), None)
    return phrase if mark is None or mark == alone else f"{phrase[:start]}{mark} "
