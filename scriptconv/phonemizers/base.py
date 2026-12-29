"""Phonemizer contract and base implementations.

The phonemizers are wrappers around external engines behind optional extras;
the zero-dependency core holds no grapheme-to-phoneme rules. The
``phonemizers`` extra provides sentence chunking (``quebra_frases``) and
language matching (``linguatag``).

Normalization is injected, not built in: ``normalizer=``, a
``(text, lang) -> str`` callable, runs inside ``phonemize_lazy``. Without it
the raw text is phonemized as written, so text with digits can read
differently here than through a TTS stack that injects its own normalizer.
"""
import abc
import copy
import dataclasses
import functools
import importlib
import inspect
import re
import string
import unicodedata
from importlib import metadata
from types import MappingProxyType
from typing import (Callable, ClassVar, Container, Iterable, Iterator, List, Literal, Mapping, Optional, Sequence, Set,
                    Tuple, Union)

from scriptconv.phonemizers.enums import Alphabet
from scriptconv.scripts import char_script
from scriptconv.version import VERSION_STR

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
# A clause ends at punctuation followed by whitespace, as in espeak-ng, so the
# "," in "10,4" or the ":" in "16:30" never splits. A lone "." is left to the
# sentence tokenizer, which knows abbreviations. An ellipsis or "|" ends a
# clause with no symbol. A match starts only where a run of marks starts and
# must reach whitespace, so the split takes linear time. Group 1 is the break:
# the first clause-ending mark of the run through the end of the run.
_CLAUSE_BREAK = re.compile(
    r"(?<![^\w\s])(?=[^\w\s]*+\s)[^\w\s]*?((?:\.\.|\u2026|[,:;!?|\u060c\u061b\u061f])[^\w\s]*+)")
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
# Starts only where a run of marks starts, so a long run is read once.
_TRAILING_PUNCTUATION = re.compile(r"(?<![^\w\s])[^\w\s]++\s*+$")
# A run of letters and digits, which ``remove_punctuation`` keeps, or one other character.
_WORD_OR_MARK = re.compile(r"(?P<word>[^\W_]+)|(?P<mark>[\W_])", re.DOTALL)
# One or more blank lines: a paragraph break.
_PARAGRAPH_BREAK = re.compile(r"(\n(?:[^\S\n]*\n)+)")
_LANG_FLAGS = re.compile(r"\([^)]+\)")
_WHITESPACE = re.compile(r"\s")
# The text before the first letter or digit: whitespace and marks.
_WORDLESS_START = re.compile(r"[\W_]*")
# Primary language tags whose question mark is ";".
_GREEK_TAGS = frozenset({"el", "ell", "gre"})
# The stress mark that the diacritize stage writes after a stressed vowel.
STRESS_MARK = "\u0301"
# The methods through which text reaches a backend.
_TEXT_METHODS = ("phonemize_string", "phonemize_to_list", "phonemize", "phonemize_lazy",
                 "phonemize_segments")


def join_sentences(sentences: Iterable[List[str]], keep_punctuation: bool = True) -> List[str]:
    """Per-sentence phonemes joined into one flat training stream, as Piper flattens them.

    A sentence that ends in a clause symbol (with *keep_punctuation*) or in a
    space joins the next one directly; any other sentence takes one space
    before the next. No sentence starts with a space. This function does not
    see the text, so it adds the space even where the text writes none, as
    after Chinese ``。``; :meth:`BasePhonemizer.phonemize_to_list` reads the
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


class FrontendError(ValueError):
    """Text could not become phonemes."""


class UnsupportedLanguageError(FrontendError):
    """A backend has no support for the language it was given."""


class StageError(FrontendError):
    """A text stage failed in strict mode."""


class UnreadTextError(FrontendError):
    """Text reached no phoneme in strict mode.

    ``unread`` holds the pieces of text that gave no phonemes.
    """

    def __init__(self, message: str, unread: Tuple[str, ...] = ()):
        super().__init__(message)
        self.unread = tuple(unread)


class ModelUnavailableError(FrontendError):
    """A model is not cached and cannot be fetched offline."""


@dataclasses.dataclass(frozen=True)
class PhonemizerIdentity:
    """What produced a phoneme sequence, for a voice to record and compare."""

    backend: str
    """The registry name, ``"tugaphone"``."""
    distribution: str
    """The distribution that holds the engine, ``"tugaphone"``."""
    version: str
    """The engine's version. For espeak-ng, the version of the binary."""
    lang: str
    """The resolved lect, ``"pt-PT-x-porto"``."""
    revision: Optional[str] = None
    """The distributions that give the phonemes, each with its installed
    version: ``scriptconv==X;<engine>==Y;<data>==Z``. A backend lists scriptconv
    first, then the sister package that holds it (scriptconv-copyleft or
    scriptconv-nonfree), then the engine, then the data distributions that
    change its output. With ``frontend`` set, the string ends with
    one ``;<name>==V`` for each name in ``text2spoken.distributions(lang)``
    (``text2spoken`` first), when text2spoken normalises the text. It is ``None`` for
    a frontend whose stages scriptconv cannot vouch for: another normaliser, a
    casing, or a diacritizer of an unknown distribution or model."""
    frontend: Optional[int] = None
    """The version of the stage order of :class:`~scriptconv.frontend.TextFrontend`.
    ``None`` for a backend called directly."""

    def differs_from(self, other: "PhonemizerIdentity") -> Tuple[str, ...]:
        """Names of the fields that differ from *other*, ``revision`` first.

        ``revision`` outranks ``version``: when both sides hold the same
        revision, the spec that gives the phonemes did not change, so a
        ``version`` difference is not reported.
        """
        same_spec = self.revision is not None and self.revision == other.revision
        names = [field.name for field in dataclasses.fields(self)
                 if getattr(self, field.name) != getattr(other, field.name)
                 and not (same_spec and field.name == "version")]
        return tuple(sorted(names, key=lambda name: name != "revision"))


@dataclasses.dataclass(frozen=True)
class UnreadRun:
    """A stretch of ``Segment.text`` that no stage read: ``text == segment.text[start:end]``."""

    text: str
    start: int
    end: int
    reason: str
    """``"normalizer"`` for a stretch that the spoken-form normaliser leaves as written, ``"backend"`` for one
    that the backend drops."""


def letter_runs_outside(text: str, scripts: Container[str], reason: str = "backend") -> List[UnreadRun]:
    """The maximal runs of letters of *text* whose script is not in *scripts*, with their combining marks."""
    runs: List[UnreadRun] = []
    start = None
    for index, char in enumerate(text):
        if char.isalpha() and char_script(char) not in scripts:
            start = index if start is None else start
        elif start is not None and unicodedata.category(char)[0] != "M":
            runs.append(UnreadRun(text[start:index], start, index, reason))
            start = None
    if start is not None:
        runs.append(UnreadRun(text[start:], start, len(text), reason))
    return runs


@dataclasses.dataclass(frozen=True)
class Segment:
    """One sentence or clause of a text that a backend reads whole.

    :meth:`BasePhonemizer.phonemize_segments` yields these in reading order.
    """

    phonemes: Tuple[str, ...]
    """The output symbols, as :meth:`BasePhonemizer.phonemize_lazy` yields them."""
    mark: Optional[str] = None
    """The clause symbol that ends the segment, a value of
    :data:`CLAUSE_PUNCTUATION`, or ``None``. The frontend appends it when it
    keeps punctuation, except to a bounded segment, which holds its marks
    among its own symbols."""
    ends_sentence: bool = True
    """Whether the segment ends a sentence."""
    streams: Mapping[str, Tuple] = dataclasses.field(default_factory=dict)
    """Side streams of the backend, such as stress, each in step with :attr:`phonemes`."""
    ends_paragraph: bool = False
    """Whether a blank line follows the segment. Only a segment that ends a sentence ends a paragraph."""
    bounded: bool = False
    """Whether :attr:`phonemes` starts with the backend's start symbol and ends
    with its end symbol, as ``<bos>`` and ``<eos>``. Where the frontend joins
    two bounded segments, the inner end and start symbols go with their stream
    values, and a segment with no mark takes :meth:`~BasePhonemizer.word_break`."""
    text: Optional[str] = None
    """The text the backend read for the segment, after the frontend's text
    stages and without an appended clause mark; ``None`` when the backend cannot say."""
    unread: Tuple[UnreadRun, ...] = ()
    """The runs of :attr:`text` that reach the listener as nothing or as raw characters, in text order.
    When :attr:`text` is ``None``, as for a backend that reads whole text, ``start`` and ``end`` index the
    staged text of the cut that the run came from, and only ``text`` identifies it."""


class MissingLanguageError(ValueError):
    """No language reached :meth:`BasePhonemizer.match_lang`: the target was ``None``, ``""`` or ``"und"``.

    This is a defect of the caller, not a language the backend lacks.
    """


def _primary_subtag(lang: str) -> str:
    """The lowercase primary subtag of *lang*, for exact matching: ``ber`` never matches ``be``."""
    return lang.lower().replace("_", "-").split("-")[0]


def _check_alphabet(phonemizer, alphabet: Alphabet,
                    supported: List[Alphabet]) -> None:
    """Raise :class:`ValueError` naming *alphabet* and the *supported* ones when *phonemizer* cannot emit it."""
    if alphabet not in supported:
        raise ValueError(
            f"{type(phonemizer).__name__} cannot emit "
            f"{Alphabet(alphabet).value!r}; supported alphabets are "
            f"{[Alphabet(a).value for a in supported]}")


def require_engine(module: str, label: str, extra: str, package: Optional[str] = None):
    """The imported *module* of an optional engine.

    Raises:
        ImportError: If it is missing; the message names *package*, the
            top-level package of *module* by default, for the *label*
            phonemizer, and the *extra* that installs it.
    """
    try:
        return importlib.import_module(module)
    except ImportError as e:
        package = package or module.split(".")[0]
        raise ImportError(
            f"{package} is required for the {label} phonemizer. "
            f"Install it with 'pip install {package}' "
            f"(or 'pip install scriptconv[{extra}]')."
        ) from e


# The packages that hold the wrappers under a copyleft or a non-commercial
# licence. Code vendored there reports the package, not scriptconv.
_SISTER_DISTRIBUTIONS = {"scriptconv_copyleft": "scriptconv-copyleft",
                         "scriptconv_nonfree": "scriptconv-nonfree"}


def _without_unread_stress_mark(method: Callable) -> Callable:
    """*method* with the stress mark removed from its text where the backend does not read it."""
    parameter = inspect.signature(method).parameters.get("lang")
    default_lang = None if parameter is None or parameter.default is parameter.empty else parameter.default

    @functools.wraps(method)
    def read(self, text, *args, **kwargs):
        lang = args[0] if args else kwargs.get("lang", default_lang)
        if text and lang and STRESS_MARK in text and not self.reads_stress_mark(lang):
            from scriptconv.diacritics import replace_stress_mark
            text = replace_stress_mark(text, lang)
        return method(self, text, *args, **kwargs)

    return read


@functools.lru_cache(maxsize=64)
def _declared(langs: frozenset, lang: str) -> bool:
    """True when linguatag matches *lang* to one of *langs*, as :meth:`BasePhonemizer.match_lang` does."""
    return bool(langs) and BasePhonemizer._match_lang(lang, sorted(langs))[1] <= 10


class BasePhonemizer(metaclass=abc.ABCMeta):
    keep_punctuation: bool = False
    """Keep clause punctuation (``, . ? ! : ;``) in the phoneme output.

    When on, :meth:`phonemize_to_list` and :meth:`phonemize_lazy` phonemize
    clause by clause and append each clause's symbol the way Piper does. A
    backend that overrides either method ignores the flag, so training and
    synthesis never disagree.
    """

    strict: bool = False
    """Raise :class:`UnreadTextError` when a pinyin backend meets a syllable
    that is not pinyin, or a digit it cannot read; off, it logs a warning and
    drops it. Only the Chinese pinyin backends and G2PW read the field.
    """

    SUPPORTED_LANGS: ClassVar[Optional[Sequence[str]]] = None
    """The language tags the backend reads, which :meth:`get_lang` matches.

    ``None`` means the backend takes any language and keeps the tag.
    """

    SUPPORTED_ALPHABETS: ClassVar[Optional[Sequence[Alphabet]]] = None
    """The alphabets the backend emits; the constructor refuses any other.

    ``None`` means the constructor checks nothing.
    """

    owned_stages: ClassVar[frozenset[str]] = frozenset()
    """Stages this backend always runs itself: ``"normalize"``, ``"diacritize"`` or both.

    A stage that runs only with an optional dependency is not owned.
    """

    accepted_hooks: ClassVar[frozenset[str]] = frozenset()
    """Stages this backend runs through a callable of the frontend: ``"normalize"``, ``"diacritize"`` or both.

    :class:`~scriptconv.frontend.TextFrontend` does not run an accepted stage
    on the text. It gives the stage to :meth:`with_hooks` as a callable that
    takes one text and binds the language, and the backend calls it where its
    engine reads text.
    """

    _hook_source: Optional[Callable[[str], Mapping[str, Callable[[str], str]]]] = None

    script_languages: ClassVar[Mapping[str, str]] = {}
    """The language of each ISO 15924 script in a text of this backend, as ``{"Latn": "en"}``.

    :class:`~scriptconv.frontend.TextFrontend` gives the map to
    :func:`text2spoken.normalize` as ``NormalizationParams.script_languages``,
    so each run of a mapped script reads in its own language.
    """

    reads_whole_text: ClassVar[bool] = False
    """The backend reads the whole text and reports its own sentence and clause
    marks through :meth:`phonemize_segments`.

    :class:`~scriptconv.frontend.TextFrontend` then does not cut the text into
    sentences for it. Only a backend that owns ``normalize`` sets it.
    """

    engine_distribution: ClassVar[Optional[str]] = None
    """The distribution that holds the engine; ``None`` for code inside the
    package that holds the wrapper (scriptconv, scriptconv-copyleft or scriptconv-nonfree)."""

    revision_distributions: ClassVar[Tuple[str, ...]] = ()
    """The distributions besides the engine whose data changes the phonemes, in
    the order that :meth:`identity` lists them."""

    stress_mark_langs: ClassVar[frozenset[str]] = frozenset()
    """Languages in which this backend reads the stress mark (U+0301 after a vowel) as stress.

    ``scripts/probe_stress_marks.py`` decides the declaration. In a language of
    :data:`scriptconv.diacritics.STRESS_LANGS` that is not declared, the mark
    is removed from the text before the backend reads it.
    """

    clause_mark_langs: ClassVar[frozenset[str]] = frozenset()
    """Languages in which this backend reads the mark that ends a clause (``, . ? ! : ;``).

    In a declared language, a backend that does not read the punctuation of
    the text gets each chunk without punctuation, then the mark that ends it,
    as :data:`CLAUSE_PUNCTUATION` writes it. So ``Cumo te chamas?`` reaches the
    backend with its ``?``. The revision of :meth:`identity` then ends in
    ``;clause_mark``.
    """

    marks_phrases: ClassVar[bool] = True
    """With ``keep_punctuation``, a dash, a bullet, a bracket and an ellipsis give a clause symbol (:func:`split_phrases`).

    ``False`` for a backend whose output is the text, where the voice learned
    the marks as written. A backend that owns ``normalize`` cuts at the clause
    marks only, because its own rules read the other marks.
    """

    writes_marks: ClassVar[bool] = False
    """With ``keep_punctuation``, the backend reads each sentence with its punctuation and writes the marks itself.

    For an engine that takes punctuated text and gives the marks back in its
    output, such as misaki. A word then keeps the context of its whole
    sentence, and the voice gets each mark that the engine writes. Without
    ``keep_punctuation`` it is read as any other backend.
    """

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        for name in _TEXT_METHODS:
            if name in cls.__dict__:
                method = cls.__dict__[name]
                if not inspect.isfunction(method):
                    raise TypeError(f"{cls.__qualname__}.{name} must be an instance method that takes "
                                    f"(self, text, lang), so that the stress mark is removed from its text "
                                    f"in a language the backend does not read it in")
                setattr(cls, name, _without_unread_stress_mark(method))

    def __init__(self, alphabet: Alphabet = Alphabet.UNICODE,
                 normalizer: Optional[Callable[[str, str], str]] = None):
        super().__init__()
        if self.SUPPORTED_ALPHABETS is not None:
            _check_alphabet(self, alphabet, self.SUPPORTED_ALPHABETS)
        self.alphabet = alphabet
        self.normalizer = normalizer

    def with_hooks(self, source: Callable[[str], Mapping[str, Callable[[str], str]]]) -> "BasePhonemizer":
        """A copy of this backend that takes the callables of :meth:`hooks` from *source*.

        *source* takes the language that the backend reads and gives the callables by stage name.
        """
        backend = copy.copy(self)
        backend._hook_source = source
        return backend

    def hooks(self, lang: str) -> Mapping[str, Callable[[str], str]]:
        """The callables of the :attr:`accepted_hooks` stages that the frontend runs for *lang*, by stage name."""
        return {} if self._hook_source is None else self._hook_source(lang)

    @abc.abstractmethod
    def phonemize_string(self, text: str, lang: str) -> str:
        raise NotImplementedError

    def unread(self, text: str, lang: str) -> Tuple[UnreadRun, ...]:
        """The runs of *text* that this backend drops. The base reports none: the engine gives no signal."""
        return ()

    def reads_stress_mark(self, lang: str) -> bool:
        """True when this backend reads the stress mark in *lang*, as :attr:`stress_mark_langs` declares."""
        return _declared(self.stress_mark_langs, lang)

    def reads_clause_mark(self, lang: str) -> bool:
        """True when this backend reads the clause mark in *lang*, as :attr:`clause_mark_langs` declares."""
        return _declared(self.clause_mark_langs, lang)

    def phonemize_to_list(self, text: str, lang: str) -> List[str]:
        """Phonemes of *text* as one flat list, without the ``normalizer`` hook.

        The list is the sentences of :meth:`phonemize_lazy` joined by the rule
        of :func:`join_sentences`, with a space between two sentences only
        where the text writes whitespace. A line break a backend prints between
        clauses becomes one space. A backend that overrides
        :meth:`phonemize_lazy` gives the whole text read by :meth:`phonemize_string`.
        """
        if self._keeps_punctuation():
            return _join(self._punctuated_sentences(text, lang))
        if type(self).phonemize_lazy is not BasePhonemizer.phonemize_lazy:
            return list(_clause_breaks_as_spaces(self.phonemize_string(text, lang)))
        return _join(self._bare_sentences(text, lang))

    def phonemize(self, text: str, lang: str) -> PhonemizedChunks:
        """One phoneme list per sentence; empty text gives none."""
        return list(self.phonemize_lazy(text, lang))

    def phonemize_lazy(self, text: str, lang: str) -> Iterator[List[str]]:
        """One phoneme list per sentence, each read only when the caller pulls it.

        The ``normalizer`` hook and the sentence split run over the whole text first.
        """
        if not text:
            return
        if self.normalizer is not None:
            text = self.normalizer(text, lang)
        if self._keeps_punctuation():
            yield from (phonemes for phonemes, _, _ in self._punctuated_sentences(text, lang))
        else:
            yield from (phonemes for phonemes, _, _ in self._bare_sentences(text, lang))

    def continues_sentence(self, before: str, after: str, lang: str) -> bool:
        """Whether the sentence split cut *before* from *after* inside one reading of this backend.

        A backend that owns ``normalize`` overrides it for the full stops that
        its own rules read as part of a word, as after an abbreviation.
        :class:`~scriptconv.frontend.TextFrontend` then gives both sentences to
        the backend as one text.
        """
        return False

    def split_sentences(self, text: str, lang: str) -> List[str]:
        """*text* split into sentences by quebra-frases, with no cut where :meth:`continues_sentence` reads on.

        Raises:
            ImportError: If the ``phonemizers`` extra is not installed.
        """
        try:
            from quebra_frases import sentence_tokenize
        except ImportError:
            raise ImportError(
                "sentence chunking needs quebra-frases — install with "
                "`pip install scriptconv[phonemizers]`") from None
        sentences: List[str] = []
        first = cursor = 0
        for sentence in sentence_tokenize(text):
            start = text.find(sentence, cursor)
            cursor = start + len(sentence)
            if sentences and self.continues_sentence(sentences[-1], sentence, lang):
                sentences[-1] = text[first:cursor]
            else:
                first = start
                sentences.append(sentence)
        return sentences

    def phonemize_segments(self, text: str, lang: str) -> Iterator[Segment]:
        """The segments of *text* in reading order.

        A backend that sets :attr:`reads_whole_text` overrides this method and
        cuts its output at its own marks. For any other backend a segment is a
        sentence of :meth:`phonemize_lazy`, and :attr:`Segment.text` is the
        stripped *text* only when there is one segment.

        Raises:
            NotImplementedError: If the backend reads whole text and does not
                override this method.
        """
        if self.reads_whole_text:
            raise NotImplementedError(f"{type(self).__name__} reads whole text and gives no segments")
        segments = [Segment(tuple(phonemes)) for phonemes in self.phonemize_lazy(text, lang)]
        if len(segments) == 1:
            segments[0] = dataclasses.replace(segments[0], text=text.strip())
        yield from segments

    def word_break(self) -> Segment:
        """The symbol that separates two words in this backend's output, with its stream values.

        The frontend writes it between two pieces with no clause symbol and
        around an inline block. A stream that the segment lacks takes 0.
        """
        return Segment((" ",))

    def mark_symbols(self, marks: str) -> Optional[Segment]:
        """The symbols that this backend writes for *marks* after a word, with their stream values, or ``None``.

        *marks* is a run of closing marks, such as ``...`` or ``?!``, or a
        quote that opens the next word, with any whitespace before them. The
        frontend reads it for the marks after an inline block.
        """
        return None

    def _bare_sentences(self, text: str, lang: str) -> Iterator[Tuple[List[str], bool, bool]]:
        """Per-sentence phonemes, each chunk of :meth:`chunk_text` read alone without punctuation.

        In Greek a ``;`` is the question mark, so it ends the sentence. The
        tags ``el``, ``ell`` and ``gre`` name Greek. A backend that owns
        ``normalize`` reads each chunk stripped but with its punctuation. Each
        sentence comes with the flags of :meth:`_punctuated_sentences`, and
        never ends in a token.
        """
        question_semicolon = _primary_subtag(lang) in _GREEK_TAGS
        sentence: List[List[str]] = []
        # a Greek ";" between two letters ended the last sentence, so the text has no space there to read
        after_mark = False
        # where the sentence's first word with phonemes starts, and where the last sentence with phonemes ends
        word: Optional[int] = None
        end = cursor = 0
        for chunk, punct, eos in self.chunk_text(text, sentences=self.split_sentences(text, lang) if text else None):
            found = cursor
            if chunk:
                found = text.find(chunk, cursor)
                cursor = found + len(chunk)
            if self._reads_punctuation(lang):
                read = chunk.strip()
            else:
                mark = split_clauses(chunk)[-1][1] if eos else _clause_mark(punct)
                read = self._without_punctuation(chunk, mark, lang)
            # drop the (lang) flags that espeak-ng writes around words of another language
            phoneme_str = _LANG_FLAGS.sub("", _clause_breaks_as_spaces(self.phonemize_string(read, lang)))
            if phoneme_str and word is None:
                word = found + _WORDLESS_START.match(chunk).end()
            sentence.append(list(phoneme_str))
            if eos or (question_semicolon and punct == ";"):
                phonemes = join_sentences(sentence, keep_punctuation=False)
                # the gap is searched only for a sentence with phonemes, so each character is read once
                yield phonemes, False, bool(phonemes and (after_mark or _WHITESPACE.search(text, end, word)))
                if phonemes:
                    end = cursor
                    after_mark = False
                after_mark = after_mark or (not eos and punct == ";")
                sentence = []
                word = None

    def _reads_punctuation(self, lang: str) -> bool:
        """True when the backend normalises *lang* itself or runs a hook, so it reads the punctuation."""
        return "normalize" in self.owned_stages or bool(self.hooks(lang))

    def _without_punctuation(self, clause: str, mark: Optional[str], lang: str) -> str:
        """*clause* without punctuation, then *mark* when the backend reads the clause mark in *lang*."""
        text = self.remove_punctuation(clause)
        return text + mark if text and mark and self.reads_clause_mark(lang) else text

    def split_clauses(self, sentence: str) -> List[Tuple[str, Optional[str]]]:
        """*sentence* as the ``(clause, mark)`` pairs that this backend reads one by one with ``keep_punctuation``."""
        if self.writes_marks:
            return [(sentence, None)]
        return split_phrases(sentence) if self._cuts_phrases() else split_clauses(sentence)

    def open_clause(self, clause: str) -> str:
        """*clause*, which another clause of its sentence follows, as this backend must read it alone.

        An ellipsis ends a sentence with ``.`` and pauses inside it with
        ``;``. A clause read alone looks like a sentence, so its last marks
        become the symbol that they give inside the sentence.
        """
        if self.writes_marks or not self._cuts_phrases():
            return clause
        # The marks at the end pause as they do before a word, so the clause is read with one.
        breaks, _ = phrase_breaks(clause + "a")
        if not breaks or clause[breaks[-1][1]:].strip():
            return clause
        start, end = breaks[-1]
        mark = _phrase_mark(clause[start:end], final=False)
        if mark is None or mark == _phrase_mark(clause[start:end], final=True):
            return clause
        return f"{clause[:start]}{mark} "

    def _cuts_phrases(self) -> bool:
        return self.marks_phrases and self._keeps_punctuation() and "normalize" not in self.owned_stages

    def _keeps_punctuation(self) -> bool:
        cls = type(self)
        return (self.keep_punctuation
                and cls.phonemize_to_list is BasePhonemizer.phonemize_to_list
                and cls.phonemize_lazy is BasePhonemizer.phonemize_lazy)

    def _punctuated_sentences(self, text: str, lang: str) -> Iterator[Tuple[List[str], bool, bool]]:
        """Per-sentence phonemes with each clause's symbol appended.

        Each clause is read alone without punctuation (a backend that owns
        ``normalize`` reads it stripped but with its punctuation, and one that
        sets :attr:`writes_marks` reads the whole sentence so), then its
        symbol follows: bare for ``. ? !``, with a space for ``, : ;``. A space
        separates two clauses of one sentence. Each sentence comes with whether
        it ends in an appended symbol, and whether the text writes whitespace
        between it and the last sentence that gave phonemes.
        """
        end = cursor = 0
        for sentence in self.split_sentences(text, lang):
            start = text.find(sentence, cursor)
            cursor = start + len(sentence)
            phonemes: List[str] = []
            ends_in_token = False
            for clause, mark in self.split_clauses(sentence):
                clause = (clause.strip() if self.writes_marks or self._reads_punctuation(lang)
                          else self._without_punctuation(clause, mark, lang))
                if not clause:
                    continue
                phoneme_str = self.phonemize_string(clause, lang)
                if not self.writes_marks:
                    # an engine that writes the marks writes the brackets of the text, not a language flag
                    phoneme_str = _LANG_FLAGS.sub("", phoneme_str)
                clause_phonemes = list(_clause_breaks_as_spaces(phoneme_str))
                if not clause_phonemes:
                    continue
                # the next clause starts a new word, as the text writes it
                if phonemes and phonemes[-1] != " ":
                    phonemes.append(" ")
                phonemes.extend(clause_phonemes)
                ends_in_token = bool(mark) or (self.writes_marks and phonemes[-1] in _CLAUSE_TOKENS)
                if mark:
                    phonemes.append(mark)
                    if mark in _PAUSE_PUNCTUATION:
                        phonemes.append(" ")
            if phonemes:
                word = start + _WORDLESS_START.match(sentence).end()
                yield phonemes, ends_in_token, bool(_WHITESPACE.search(text, end, word))
                end = cursor

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        """The tag that the backend reads for *target_lang*.

        A backend with no :attr:`SUPPORTED_LANGS` takes any language and keeps it.

        Raises:
            ValueError: If no supported language is close to *target_lang*.
        """
        if cls.SUPPORTED_LANGS is None:
            return target_lang
        return cls.match_lang(target_lang, cls.SUPPORTED_LANGS)

    @staticmethod
    def _match_lang(target_lang: str, valid_langs: Union[str, List[str]]):
        """Closest supported language and its distance (linguatag closest_lang)."""
        from linguatag import closest_lang, lang_distance
        if isinstance(valid_langs, str):
            valid_langs = [valid_langs]
        if target_lang in valid_langs:
            return target_lang, 0
        best_lang = closest_lang(target_lang, valid_langs, max_distance=10)
        if best_lang is None:
            return "und", 10000
        return best_lang, lang_distance(target_lang, best_lang)

    @staticmethod
    def match_lang(target_lang: str, valid_langs: List[str]) -> str:
        """The supported language in *valid_langs* closest to *target_lang*.

        Raises:
            MissingLanguageError: If no language reached the matcher at all
                (``None``/``""``/``"und"``).
            UnsupportedLanguageError: If the language code is unsupported.
        """
        if target_lang in (None, "", "und"):
            raise MissingLanguageError(
                f"no language provided to phonemize: {target_lang!r}")
        lang, score = BasePhonemizer._match_lang(target_lang, valid_langs)
        if score > 10:
            raise UnsupportedLanguageError(f"unsupported language code: {target_lang}")
        return lang

    def _engine_release(self) -> Tuple[str, str]:
        """The distribution that produced the phonemes, and its version."""
        if self.engine_distribution is not None:
            return self.engine_distribution, metadata.version(self.engine_distribution)
        sister = _SISTER_DISTRIBUTIONS.get(type(self).__module__.partition(".")[0])
        if sister is not None:
            return sister, metadata.version(sister)
        return "scriptconv", VERSION_STR

    def _installed_engine_release(self, lang: str) -> Tuple[str, str]:
        """:meth:`_engine_release`, or the ImportError that phonemizing raises when the engine is not installed."""
        try:
            return self._engine_release()
        except metadata.PackageNotFoundError:
            self.phonemize_string("x", lang)
            raise

    def _revision_distributions(self, lang: str) -> Tuple[str, ...]:
        """The data distributions that change the phonemes of *lang*: :attr:`revision_distributions`."""
        return self.revision_distributions

    def _engine_revision(self, lang: str) -> str:
        """The engine part of the revision for *lang*: ``engine==version``, then
        ``;name==version`` for each installed distribution of
        :meth:`_revision_distributions`. Empty for code inside scriptconv."""
        releases = {}
        if self.engine_distribution is not None:
            name, version = self._installed_engine_release(lang)
            releases[name] = version
        for name in self._revision_distributions(lang):
            try:
                releases.setdefault(name, metadata.version(name))
            except metadata.PackageNotFoundError:
                pass
        return ";".join(f"{name}=={release}" for name, release in releases.items())

    def identity(self, lang: str) -> PhonemizerIdentity:
        """What phonemizes *lang* here: the engine, its version, the lect and the revision.

        ``revision`` is ``scriptconv==X``, then ``;name==version`` for the
        sister package that holds the backend (scriptconv-copyleft or
        scriptconv-nonfree), then ``;`` and :meth:`_engine_revision`: the
        engine distribution and :attr:`revision_distributions`, or the value
        that the engine itself gives, then ``;clause_mark`` when the backend
        reads the clause mark in the language (:attr:`clause_mark_langs`). A
        data distribution that is not installed stays out of the string.

        Raises:
            ImportError: If the engine is not installed.
            UnsupportedLanguageError: If the backend does not support *lang*.
        """
        from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY
        names = {cls_name: member.value
                 for member, (_, cls_name, _) in PHONEMIZER_REGISTRY.items()}
        backend = next((names[cls.__name__] for cls in type(self).__mro__
                        if cls.__name__ in names), type(self).__name__)
        distribution, version = self._installed_engine_release(lang)
        resolved = self.get_lang(lang)
        parts = [f"scriptconv=={VERSION_STR}"]
        if sister := _SISTER_DISTRIBUTIONS.get(type(self).__module__.partition(".")[0]):
            parts.append(f"{sister}=={metadata.version(sister)}")
        if engine := self._engine_revision(resolved):
            parts.append(engine)
        if self.reads_clause_mark(resolved):
            parts.append("clause_mark")
        revision = ";".join(parts)
        return PhonemizerIdentity(backend, distribution, version, resolved, revision)

    @staticmethod
    def remove_punctuation(text):
        """*text* without Unicode punctuation (category P), stripped.

        An apostrophe or hyphen between two letters stays ("don't"), and any
        Unicode hyphen there becomes ``-``. Any mark between two digits stays
        ("16:30", "10,4"). A hyphen between a letter and a digit ("COVID-19")
        or a dash between two words ("Lisboa–Porto") becomes a space, and so
        does a run of marks read as ``!`` or ``?`` between a letter or digit
        and a letter ("Sim!Não"), and a "," or ";" between two letters
        ("sim,não"). Two or more hyphens or dashes between words
        read as one dash and give one space; they never join the words.

        Between two letters with no space, a run of ``/ ( ) [ ] …``, double
        quotes and ``.`` gives one space ('said("yes")and'). A single ``.``
        gives one only from a lower-case to an upper-case letter
        ("end.Start"); between other letters it is removed ("e.g" gives "eg").
        """
        out = []
        separates = False
        skip = 0
        for match in _WORD_OR_MARK.finditer(text):
            if match.lastgroup == "word":
                out.append(match.group())
                continue
            i = match.start()
            if i < skip:
                continue
            c = match.group()
            if c in ("'", "’") and _between_letters(text, i):
                out.append(c)
                continue
            if c in _HYPHENS and _between_letters(text, i):
                out.append("-")
                continue
            if c in _JOINED_CLAUSE_MARKS and _between_letters(text, i):
                out.append(" ")
                continue
            if c == "." or c in _WORD_BREAK_MARKS:
                end = i + 1
                while end < len(text) and (text[end] == "." or text[end] in _WORD_BREAK_MARKS):
                    end += 1
                before = text[_base_before(text, i)]
                if i > 0 and end < len(text) and before.isalpha() and text[end].isalpha() \
                        and (end - i > 1 or c != "." or (before.islower() and text[end].isupper())):
                    out.append(" ")
                    skip = end
                    continue
            if c in _SEPARATING_MARKS:
                if i == 0 or text[i - 1] not in _SEPARATING_MARKS:
                    end = i
                    while end < len(text) and text[end] in _SEPARATING_MARKS:
                        end += 1
                    letter = i - 1
                    while letter > 0 and unicodedata.category(text[letter]).startswith("M"):
                        letter -= 1
                    separates = (i > 0 and text[letter].isalnum()
                                 and end < len(text) and text[end].isalpha())
                    if separates:
                        out.append(" ")
                if separates:
                    continue
            if 0 < i < len(text) - 1 \
                    and text[i - 1].isdigit() and text[i + 1].isdigit():
                out.append(c)
                continue
            if c in _DASH_RUN:
                end = i + 1
                while end < len(text) and text[end] in _DASH_RUN:
                    end += 1
                if end - i > 1:
                    skip = end
                    letter = i - 1
                    while letter > 0 and unicodedata.category(text[letter]).startswith("M"):
                        letter -= 1
                    if letter >= 0 and text[letter].isalnum() \
                            and end < len(text) and text[end].isalnum():
                        out.append(" ")
                    continue
            if (c in _HYPHENS or c in _DASHES) and _between_letters(text, i, str.isalnum):
                out.append(" ")
                continue
            if unicodedata.category(c).startswith("P"):
                continue
            out.append(c)
        return "".join(out).strip()

    @staticmethod
    def chunk_text(text: str, delimiters: Optional[List[str]] = None,
                   sentences: Optional[Sequence[str]] = None) -> TextChunks:
        """Split *text* into sentences, or take its *sentences* as given, and split each sentence at *delimiters*.

        *delimiters* defaults to ``[":", ";", "...", "|"]``. ``:`` cuts only
        before whitespace or the end; ``;`` also cuts between two letters, as
        :func:`clause_breaks` reads it. Any other delimiter cuts unless it
        stands between two digits. Each chunk is ``(text, terminator,
        end_of_sentence)``, the text stripped, the terminator the delimiter
        after it or the sentence's final ASCII punctuation (``"."`` when there
        is none). Empty *text* gives one empty chunk.
        """
        if not text:
            return [('', '', True)]

        if sentences is None:
            try:
                from quebra_frases import sentence_tokenize
            except ImportError:
                raise ImportError(
                    "sentence chunking needs quebra-frases — install with "
                    "`pip install scriptconv[phonemizers]`") from None
            sentences = sentence_tokenize(text)

        delimiters = tuple(delimiters or (":", ";", "...", "|"))
        splitter = _chunk_splitter(delimiters)
        results: TextChunks = []
        for sentence in sentences:
            default_punc = sentence[-1] if sentence and sentence[-1] in string.punctuation else "."
            parts = []
            start = 0
            if ";" in delimiters:
                for i, c in enumerate(sentence):
                    if c == ";" and _between_letters(sentence, i):
                        parts += splitter.split(sentence[start:i]) + [";"]
                        start = i + 1
            parts += splitter.split(sentence[start:])
            for i in range(0, len(parts), 2):
                delimiter = parts[i + 1] if i + 1 < len(parts) else default_punc
                results.append((parts[i].strip(), delimiter.strip(), i + 2 >= len(parts)))
        return results


@functools.lru_cache(maxsize=64)
def _chunk_splitter(delimiters: Tuple[str, ...]) -> "re.Pattern[str]":
    # ":" and ";" cut only before whitespace, so "16:30", "EU:n" and the Bengali
    # "নি:সন্দেহে" stay whole; a ";" between two letters cuts in chunk_text
    alternatives = []
    for delimiter in delimiters:
        escaped = re.escape(delimiter)
        alternatives.append(f"{escaped}(?=\\s|$)" if delimiter in (":", ";")
                            else f"(?:(?<!\\d){escaped}|{escaped}(?!\\d))")
    return re.compile(f"({'|'.join(alternatives)})")


class GraphemePhonemizer(BasePhonemizer):
    """The text itself as the phonemes, after the character rules below.

    A hyphen between two letters stays, as in ``motse-moholo``; any other
    hyphen becomes a space. ``stress_notation`` writes the stress mark of a
    :data:`scriptconv.diacritics.STRESS_LANGS` language: ``"acute"`` keeps
    U+0301, ``"plus"`` writes ``+`` before the stressed vowel (``прив+ет``),
    and ``"none"`` removes it. In any other language an acute is spelling and stays.
    """
    marks_phrases = False
    STRESS_NOTATIONS = ("acute", "plus", "none")
    whitespace_re = re.compile(r"\s+")

    lowercase: bool = True
    """Lowercase the text before the character rules."""
    in_word_chars: str = "-"
    """Characters that stay as written between two letters. Elsewhere
    :attr:`replace_chars` applies to them."""
    replace_chars: Mapping[str, str] = MappingProxyType({";": ",", "-": " ", ":": ","})
    """Each character and the text that replaces it."""
    drop_chars: str = '<>()[]"'
    """Characters removed after :attr:`replace_chars`."""
    _RULES = ("lowercase", "in_word_chars", "replace_chars", "drop_chars", "whitespace_re")

    def __init__(self, alphabet: Alphabet = Alphabet.UNICODE,
                 normalizer: Optional[Callable[[str, str], str]] = None,
                 stress_notation: str = "acute", *,
                 lowercase: Optional[bool] = None,
                 in_word_chars: Optional[str] = None,
                 replace_chars: Optional[Mapping[str, str]] = None,
                 drop_chars: Optional[str] = None):
        """Each character rule that is not None replaces the class default for this instance, as in
        ``GraphemePhonemizer(in_word_chars="")``, which turns every hyphen into a space."""
        if stress_notation not in self.STRESS_NOTATIONS:
            raise ValueError(f"stress_notation must be one of {self.STRESS_NOTATIONS}, "
                             f"not {stress_notation!r}")
        super().__init__(alphabet, normalizer)
        self.stress_notation = stress_notation
        rules = {"lowercase": lowercase, "in_word_chars": in_word_chars,
                 "replace_chars": None if replace_chars is None else dict(replace_chars),
                 "drop_chars": drop_chars}
        for name, value in rules.items():
            if value is not None:
                setattr(self, name, value)

    def reads_stress_mark(self, lang: str) -> bool:
        """The output writes the mark, in every language, unless the notation is ``"none"``."""
        return self.stress_notation != "none"

    def phonemize_string(self, text: str, lang: str) -> str:
        """*text* after the character rules; *lang* matters only for the ``"plus"`` stress notation."""
        if self.lowercase:
            text = text.lower()
        text = "".join(char if char in self.in_word_chars and _between_letters(text, i)
                       else self.replace_chars.get(char, char)
                       for i, char in enumerate(text))
        text = text.translate(dict.fromkeys(map(ord, self.drop_chars)))
        text = self.whitespace_re.sub(" ", text).strip()
        if self.stress_notation == "plus":
            from scriptconv.diacritics import replace_stress_mark
            text = replace_stress_mark(text, lang, before="+")
        return text


class UnicodeCodepointPhonemizer(BasePhonemizer):
    """The codepoints of the text in a Unicode normal form; NFD splits accents into their own codepoints."""
    marks_phrases = False

    def __init__(self, form: Literal["NFC", "NFD", "NFKC", "NFKD"] = "NFD"):
        self.form = form
        super().__init__(Alphabet.UNICODE)

    def reads_stress_mark(self, lang: str) -> bool:
        """The output is the text's codepoints, so the mark is one of them in every language."""
        return True

    def phonemize_string(self, text: str, lang: str) -> str:
        """*text* in the normal form :attr:`form`; *lang* is ignored."""
        return unicodedata.normalize(self.form, text)
