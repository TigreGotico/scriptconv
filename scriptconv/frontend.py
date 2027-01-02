"""The text frontend: text stages and a phonemizer backend in one fixed order.

:class:`TextFrontend` takes text to phonemes. Every path runs the same order:

1. Split out inline ``[[phonemes]]`` blocks. No stage reads the text inside a
   block, and its symbols reach the output as written. A block reads as one
   word, and the closing marks after it are its marks. A text can also be a
   sequence of text and :class:`Phonemes`.
2. Run the normalisation hook on the whole text, if the caller set one.
   Every stage reads its text without the whitespace at its edges, and that
   whitespace goes back around the result.
3. Apply casing, if the call sets a casing function.
4. Cut the normalised text into sentences, or into clauses at ``clause``
   size.
5. For each sentence or clause, lazily: diacritize, then run the backend.
   The backend cuts a sentence into clauses and appends the clause symbols.
   With :attr:`FrontendConfig.corrections`, the frontend respells the text
   for the engine just before the backend, and corrects the phonemes just
   after.
6. Group the sentences into chunks of the size :class:`Chunk` names, and
   join them by the rule of
   :func:`~scriptconv.phonemizers.base.join_sentences`.

A sentence split on raw text cuts at full stops that belong to the reading, as
in ``"Prof. Smith arrived."``, so the split runs after normalisation.

The frontend skips a stage that the backend names in ``owned_stages``, because
the backend runs it itself. For a stage that the backend names in
``accepted_hooks``, the frontend gives the backend a callable that runs the
stage, and the backend calls it where its engine reads text. scriptconv does not normalise text. The hook is
off by default, and :func:`spoken_normalizer` returns ``text2spoken.normalize``
for it.

A backend that owns ``normalize`` reads the text with its own rules, so the
frontend cannot cut it for that backend:

- A backend that sets ``reads_whole_text`` gets the whole text and reports its
  own sentences and clauses through ``phonemize_segments``. The frontend
  appends the clause symbols and groups the segments. Above
  :attr:`FrontendConfig.whole_text_limit` characters, the frontend first cuts
  the text at its paragraph breaks.
- Any other owner of ``normalize`` gets the text cut into sentences as
  written, by its own ``split_sentences``: the backend undoes a cut inside
  one of its readings, as tugaphone does after ``apto.`` in ``apto. 31``.

A backend that owns ``normalize`` gets no casing. Casing would change the
text before the backend normalises it, and ``15H30`` in capitals is no longer
a time to tugaphone.

With ``strict=False`` a failed stage logs a warning and the text continues
without that stage. With ``strict=True`` it raises :class:`StageError`.

A phoneme part reads as one word, also for the sentence tokenizer. The closing
marks after it are the marks of that word. Nothing else is special.
"""
import copy
import dataclasses
import difflib
import enum
import functools
import importlib.util
import itertools
import logging
import re
import threading
import unicodedata
from importlib import metadata
from typing import (Callable, Dict, Iterable, Iterator, List, Mapping, NamedTuple, Optional, Sequence,
                    Tuple, Union)

from scriptconv.corrections import Corrections, corrected_segments, espeak_corrections
from scriptconv.diacritics import _DIACRITIZER_PACKAGES, _diacritizer_family, diacritize
from scriptconv.graph import ConversionGraph, Edge
from scriptconv.parts import Part, Phonemes, Text, _normal_parts, parts_of
from scriptconv.phonemizers.base import (
    _CLAUSE_TOKENS,
    _PARAGRAPH_BREAK,
    _PAUSE_PUNCTUATION,
    _WHITESPACE,
    _WORDLESS_START,
    BasePhonemizer,
    PhonemizerIdentity,
    Segment,
    StageError,
    UnreadRun,
    UnreadTextError,
)
from scriptconv.phonemizers.enums import Alphabet, Phonemizer
from scriptconv.phonemizers.marks import (_ENDS_WORD, _TRAILING_PUNCTUATION, _clause_mark, _is_closing_mark,
                                          clause_texts, paragraphs, with_gaps)
from scriptconv.phonemizers.registry import get_phonemizer, phonemizer_for_lang
from scriptconv.phonemizers.segments import shifted_runs

__all__ = ["Chunk", "Stages", "FrontendConfig", "Corrections", "TextFrontend", "spoken_normalizer",
           "espeak_corrections", "Phonemes", "parts_of",
           "FRONTEND_VERSION", "WHOLE_TEXT_LIMIT"]

LOG = logging.getLogger(__name__)

FRONTEND_VERSION = 2
"""The version of the stage order, in :meth:`TextFrontend.identity`. A change
to the stages raises it. Version 1 cut the raw text into sentences before
normalisation."""

# One dizione call on English text dense in dates and prices stays under 100 ms up to this size
# (scripts/time_owner_backends.py, output in scripts/time_owner_backends.txt); at 2,000 characters
# one run took 100.5 ms.
WHOLE_TEXT_LIMIT = 1_750
"""The default of :attr:`FrontendConfig.whole_text_limit`."""

# A lower-case word that stands for a part in the sentence tokenizer. No stage or phonemizer reads it.
_PART_WORD = "casa"
# A text with none of these has nothing for the normaliser to leave unread.
_UNREAD_CANDIDATE = re.compile(r"[\d%$€£¥°²³½+=<>@#&/§]")
# linguatag puts "ar" with any region, and each individual Arabic language in
# Arabic script, at 5 or less from "ar". Those languages diacritize by default.
_ARABIC_DISTANCE = 5
# A caller builds one Stages value for each language it reads, and a few more for chunk or diacritizer choices.
_MAX_READERS = 32


def spoken_normalizer() -> Callable[[str, str], str]:
    """``text2spoken.normalize``, for :attr:`FrontendConfig.normalizer`.

    Raises:
        ImportError: If the ``normalize`` extra is not installed.
    """
    try:
        from text2spoken import normalize
    except ImportError as e:
        raise ImportError(
            "the spoken-form normaliser needs text2spoken — install with "
            "`pip install scriptconv[normalize]`") from e
    return normalize


class Chunk(str, enum.Enum):
    """What :meth:`TextFrontend.phonemize_lazy` yields in one step.

    The stage order is the same at every size, and one rule joins the chunks
    of every size: the chunks joined by the rule of
    :func:`~scriptconv.phonemizers.base.join_sentences` are
    :meth:`TextFrontend.phonemize_flat`. So the size moves only the cuts. At
    ``clause`` size the backend reads each clause alone, so a reading that
    needs a word of the next clause can change.
    """

    SENTENCE = "sentence"
    """One sentence. Live speech."""
    CLAUSE = "clause"
    """One clause. Faster first audio on long sentences."""
    PARAGRAPH = "paragraph"
    """The text between blank-line breaks. Fewer false sentence ends."""
    NONE = "none"
    """The whole text. Offline rendering and dataset work."""


@dataclasses.dataclass(frozen=True)
class Stages:
    """The text stages of one call.

    A value of ``None`` takes the frontend's own value.
    """

    normalize: Optional[bool] = None
    """``False`` skips the normalisation hook. ``None`` takes the frontend's
    value, and when that is ``None`` too, the hook runs."""
    diacritize: Optional[bool] = None
    """``None`` takes the frontend's value. When that is ``None`` too, Arabic
    diacritizes and every other language does not."""
    diacritizer_model: Optional[str] = None
    lang: Optional[str] = None
    """The language of the text. A cloning reference has its own language."""
    casing: Optional[Callable[[str], str]] = None
    """Runs after normalisation. Only training sets one. A backend that owns
    ``normalize`` gets no casing."""
    chunk: Optional[Chunk] = None
    """The chunk size, a :class:`Chunk` or its value such as ``"clause"``.
    ``None`` takes the frontend's value, and when that is ``None`` too, a
    chunk is a sentence.

    Raises:
        ValueError: If the value is not a :class:`Chunk` value.
    """

    def __post_init__(self):
        if self.chunk is not None:
            try:
                chunk = Chunk(self.chunk)
            except ValueError:
                values = ", ".join(repr(c.value) for c in Chunk)
                raise ValueError(f"chunk {self.chunk!r} is not one of {values}") from None
            object.__setattr__(self, "chunk", chunk)


@dataclasses.dataclass(frozen=True)
class FrontendConfig:
    """What a :class:`TextFrontend` is built from."""

    lang: str
    phonemizer: Optional[Phonemizer] = None
    """``None`` takes the default backend for :attr:`phonemizer_lang`, else for :attr:`lang`."""
    alphabet: Alphabet = Alphabet.IPA
    model: Optional[str] = None
    stages: Stages = Stages()
    normalizer: Optional[Callable[[str, str], str]] = None
    """A ``(text, lang) -> str`` hook. ``None`` means no normalisation."""
    phonemizer_lang: Optional[str] = None
    """The language the backend reads when it differs from :attr:`lang`, the
    text language: a voice trained with the espeak voice ``lfn`` for Twi text.
    Normalisation, diacritization and casing keep :attr:`lang`. A call with
    another :attr:`Stages.lang` phonemizes in that language."""
    keep_punctuation: bool = False
    strict: bool = False
    whole_text_limit: Optional[int] = WHOLE_TEXT_LIMIT
    """Above this many characters, the frontend cuts the text at its paragraph
    breaks before a ``reads_whole_text`` backend reads it. ``None`` turns the
    cut off."""
    corrections: Optional[Corrections] = None
    """The :class:`Corrections` of what the backend's engine misreads.
    ``None`` means the engine's own phonemes. A backend that sets
    ``reads_whole_text`` or names ``accepted_hooks`` takes none: the frontend
    never sees the text that its engine reads.

    Raises:
        ValueError: If the backend sets ``reads_whole_text`` or names ``accepted_hooks``.
    """


def _sentence_tokenize(text: str) -> List[str]:
    """*text* split into sentences by quebra-frases.

    Raises:
        ImportError: If the ``phonemizers`` extra is not installed.
    """
    try:
        from quebra_frases import sentence_tokenize
    except ImportError:
        raise ImportError(
            "sentence chunking needs quebra-frases — install with "
            "`pip install scriptconv[phonemizers]`") from None
    return sentence_tokenize(text)


def _paragraph_sentences(text: str) -> List[List[str]]:
    """The sentences of each paragraph of *text*.

    The cut at the blank lines comes first, so a paragraph break ends a
    sentence also where the sentence split sees none, as after a title or
    a ``!``.
    """
    return [_sentence_tokenize(paragraph) for paragraph in paragraphs(text) if paragraph.strip()]


class _MarkRun(NamedTuple):
    """The marks that follow a part: their text, their symbols, and the streams of a table."""

    run: str = ""
    symbols: Sequence[str] = ()
    streams: Optional[Mapping] = None


@dataclasses.dataclass
class _Piece:
    """A sentence or clause as the frontend reads it, or several of them joined."""

    phonemes: List[str]
    ends_in_token: bool = False
    """Whether :attr:`phonemes` ends in a clause symbol, which joins the next
    piece with no space. A bounded piece that ends in a block with no
    whitespace after it in the text joins the next piece with no space too."""
    ends_sentence: bool = True
    ends_paragraph: bool = False
    streams: Dict[str, List] = dataclasses.field(default_factory=dict)
    """The backend's side streams, in step with :attr:`phonemes`."""
    bounds: Optional[Tuple[Segment, Segment]] = None
    """The backend's start and end symbols, with their stream values, for a
    piece of bounded segments. :attr:`phonemes` holds neither: :meth:`closed`
    writes them around a chunk, so a join or a block works inside them."""
    text: Optional[str] = None
    """The staged source text of the piece, or ``None`` where the frontend
    cannot say. The first piece of a part holds the part's text, and each
    later piece of that part holds ``""``."""
    spaced: bool = True
    """Whether the text writes whitespace between the piece before and the
    first word of this one. The first piece of a text part counts as spaced."""
    unread: Tuple[UnreadRun, ...] = ()
    """The runs of :attr:`text` that no stage read."""

    @classmethod
    def of(cls, segment: Segment) -> "_Piece":
        """*segment* as a piece, without its start and end symbols when it is bounded."""
        streams = segment.streams
        if not segment.bounded:
            return cls(list(segment.phonemes), ends_sentence=segment.ends_sentence,
                       streams={name: list(values) for name, values in streams.items()})
        start = Segment(segment.phonemes[:1], streams={name: values[:1] for name, values in streams.items()})
        end = Segment(segment.phonemes[-1:], streams={name: values[-1:] for name, values in streams.items()})
        return cls(list(segment.phonemes[1:-1]), ends_sentence=segment.ends_sentence,
                   streams={name: list(values[1:-1]) for name, values in streams.items()}, bounds=(start, end))

    def closed(self, space: Segment) -> "_Piece":
        """The piece with its start and end symbols written around it. A *space* before the end symbol goes."""
        if self.bounds is None:
            return self
        start, end = self.bounds
        size = len(self.phonemes)
        if size and self.phonemes[-len(space.phonemes):] == list(space.phonemes):
            size -= len(space.phonemes)
        body = {name: values[:size] for name, values in self.streams.items()}
        piece = dataclasses.replace(self, phonemes=[], streams={})
        for symbols, streams in ((start.phonemes, start.streams), (self.phonemes[:size], body),
                                 (end.phonemes, end.streams)):
            piece.add(symbols, streams)
        return piece

    def add(self, symbols: Sequence[str], streams: Optional[Mapping[str, Sequence]] = None) -> None:
        """Append *symbols*, with the values of *streams*. A stream that *streams* lacks takes 0."""
        streams = streams or {}
        for name in streams.keys() - self.streams.keys():
            self.streams[name] = [0] * len(self.phonemes)
        self.phonemes.extend(symbols)
        for name, values in self.streams.items():
            values.extend(streams.get(name, (0,) * len(symbols)))

    def pop(self) -> None:
        """Remove the last symbol and its stream values."""
        self.phonemes.pop()
        for values in self.streams.values():
            values.pop()


def _join_bounded_sentences(segments: Iterable[Segment]) -> Iterator[Segment]:
    """*segments* with the bounded clauses of one sentence joined into one segment, lazily.

    The inner end and start symbols go, with their stream values. A segment
    that is not bounded, or has no phonemes, ends the run and passes as it is.
    ``text`` joins with one space; the flags come from the last clause. A
    stream of the first clause that a later clause lacks raises ``ValueError``.
    """
    held: Optional[Segment] = None
    for segment in segments:
        if held is not None:
            if segment.bounded and segment.phonemes:
                for name in held.streams:
                    if name not in segment.streams:
                        raise ValueError(f"cannot join clauses: stream {name!r} is missing from a later clause")
                held = dataclasses.replace(
                    held, phonemes=held.phonemes[:-1] + segment.phonemes[1:],
                    streams={name: tuple(values[:-1]) + tuple(segment.streams[name][1:])
                             for name, values in held.streams.items()},
                    ends_sentence=segment.ends_sentence, ends_paragraph=segment.ends_paragraph,
                    text=" ".join(t for t in (held.text, segment.text) if t) or held.text,
                    unread=held.unread + shifted_runs(segment.unread, len(held.text) + 1 if held.text else 0))
                if held.ends_sentence:
                    yield held
                    held = None
                continue
            yield held
            held = None
        if segment.bounded and segment.phonemes and not segment.ends_sentence:
            held = segment
        else:
            yield segment
    if held is not None:
        yield held


def _join(pieces: Iterable[_Piece], space: Segment) -> _Piece:
    """*pieces* joined into one by the rules of tts-punctuation.

    A piece that ends in a clause symbol or in the word break *space* joins
    the next piece with no space, and any other piece takes *space* before
    the next, as :func:`~scriptconv.phonemizers.base.join_sentences` joins
    sentences, where the text writes whitespace between the two pieces
    (:attr:`_Piece.spaced`). The texts of the pieces join in the same way.
    The start and end symbols of bounded pieces stay out of the
    join, so where two of them join, the inner end and start symbols go with
    their stream values. Every :class:`Chunk` size and
    :meth:`TextFrontend.phonemize_flat` join by this function.
    """
    joined = _Piece([])
    texts = []
    for piece in pieces:
        if not piece.phonemes:
            continue
        if joined.phonemes and piece.spaced and not (
                joined.ends_in_token or joined.phonemes[-1] == space.phonemes[0]):
            joined.add(space.phonemes, space.streams)
        joined.add(piece.phonemes, piece.streams)
        joined.bounds = joined.bounds or piece.bounds
        joined.ends_in_token = piece.ends_in_token
        joined.ends_sentence = piece.ends_sentence
        joined.ends_paragraph = piece.ends_paragraph
        texts.append((piece.spaced, piece.text, piece.unread))
    if texts and all(text is not None for _, text, _ in texts):
        parts = []
        runs = []
        size = 0
        for spaced, text, unread in texts:
            if text:
                if parts and spaced:
                    parts.append(" ")
                    size += 1
                runs.extend(shifted_runs(unread, size))
                parts.append(text)
                size += len(text)
        joined.text = "".join(parts)
        joined.unread = tuple(runs)
    else:
        joined.unread = tuple(run for _, _, unread in texts for run in unread)
    return joined


def _mark_groups(text: str) -> List[Tuple[str, str]]:
    """*text* in NFD as ``(character, combining marks after it)`` pairs."""
    groups: List[Tuple[str, str]] = []
    for char in unicodedata.normalize("NFD", text):
        if groups and unicodedata.category(char) == "Mn":
            groups[-1] = (groups[-1][0], groups[-1][1] + char)
        else:
            groups.append((char, ""))
    return groups


def _added_marks(text: str, marked: str) -> str:
    """*text* with the combining marks that *marked* adds to its characters.

    A diacritizer can change letters, as Arabic alif maqsura or a tatweel. The
    characters of *text* stay, and each one that *marked* keeps takes the marks
    that *marked* adds to it, so the marks are the only change.
    """
    before, after = _mark_groups(text), _mark_groups(marked)
    added = [""] * len(before)
    matcher = difflib.SequenceMatcher(None, [c for c, _ in before], [c for c, _ in after], autojunk=False)
    for i, j, size in matcher.get_matching_blocks():
        for k in range(size):
            added[i + k] = "".join(m for m in after[j + k][1] if m not in before[i + k][1])
    return unicodedata.normalize("NFC", "".join(char + own + extra for (char, own), extra in zip(before, added)))


class TextFrontend:
    """Text to phonemes through the fixed stage order.

    ``backend`` takes a phonemizer instance. ``None`` builds the one that
    ``config`` names. The frontend reads the backend with
    ``config.keep_punctuation`` and ``config.strict``. When an instance holds
    other values, the frontend reads a shallow copy with the configured values,
    so the caller's instance does not change.

    Raises:
        UnsupportedLanguageError: If the backend does not support the language.
        ImportError: In strict mode, if the diacritizer that the language needs
            is not installed. The message names the extra.
    """

    def __init__(self, config: FrontendConfig, backend: Optional[BasePhonemizer] = None):
        if backend is None:
            if config.phonemizer is None:
                backend = phonemizer_for_lang(config.phonemizer_lang or config.lang, config.alphabet,
                                              model=config.model)
            else:
                backend = get_phonemizer(config.phonemizer, config.alphabet, config.model)
        if (backend.keep_punctuation, backend.strict) != (config.keep_punctuation, config.strict):
            backend = copy.copy(backend)
            backend.keep_punctuation = config.keep_punctuation
            backend.strict = config.strict
        if config.corrections is not None and (backend.reads_whole_text or backend.accepted_hooks):
            does = "reads whole text" if backend.reads_whole_text else "runs text stages inside its engine"
            raise ValueError(f"{type(backend).__name__} {does}, so the frontend cannot correct it")
        self.config = config
        self.backend = backend
        self._space = backend.word_break()
        self._casing_skipped = False
        self._readers: Dict[Stages, BasePhonemizer] = {}
        self._readers_lock = threading.Lock()
        stages = self._resolve(None)
        backend.get_lang(self._backend_lang(stages.lang))
        if config.strict and stages.diacritize:
            package, extra = _DIACRITIZER_PACKAGES.get(
                _diacritizer_family(stages.lang), (None, None))
            if package and importlib.util.find_spec(package) is None:
                raise ImportError(
                    f"diacritization for {stages.lang!r} needs {package} — install "
                    f"with `pip install scriptconv[{extra}]`")

    def _reader(self, stages: Stages) -> BasePhonemizer:
        """The backend for one call with the resolved *stages*, with the hooks of those stages."""
        if not self.backend.accepted_hooks:
            return self.backend
        with self._readers_lock:
            reader = self._readers.pop(stages, None)
        if reader is None:
            hooks = self._hooks(stages)
            reader = self.backend.with_hooks(lambda lang: hooks)
        with self._readers_lock:
            self._readers[stages] = reader
            if len(self._readers) > _MAX_READERS:
                del self._readers[next(iter(self._readers))]
        return reader

    def _hooks(self, stages: Stages) -> Dict[str, Callable[[str], str]]:
        """The stages of :attr:`~scriptconv.phonemizers.base.BasePhonemizer.accepted_hooks` that *stages* runs,
        each as a callable on one text."""
        accepted = self.backend.accepted_hooks
        hooks = {}
        if "normalize" in accepted and (stages.normalize and self.config.normalizer is not None
                                        or stages.casing is not None):
            hooks["normalize"] = functools.partial(self._read, stages=stages, hooked=True)
        if "diacritize" in accepted and stages.diacritize:
            hooks["diacritize"] = functools.partial(self._marks, stages=stages)
        return hooks

    def _backend_lang(self, lang: str) -> str:
        """The language the backend reads for text in *lang*. Tag case has no
        meaning (RFC 5646 section 2.1.1), and ``_`` reads as ``-``."""
        from linguatag import standardize_lang
        same = standardize_lang(lang) == standardize_lang(self.config.lang)
        return self.config.phonemizer_lang if self.config.phonemizer_lang and same else lang

    def with_backend(self, backend: BasePhonemizer) -> "TextFrontend":
        """A frontend with this configuration and another backend instance."""
        return TextFrontend(self.config, backend)

    def phonemize_lazy(self, text: Text, stages: Optional[Stages] = None) -> Iterator[List[str]]:
        """Phonemes of *text*, one list per chunk, as each chunk is read.

        :attr:`Stages.chunk` sets the chunk: a sentence, a clause, the
        sentences of a paragraph, or every sentence. The stages run in the same
        order at every size, and the sentences of a chunk join by the rule of
        :meth:`phonemize_flat`. A clause symbol with another clause after it in
        its sentence takes a space after it. A paragraph break also ends a
        sentence.

        A block's symbols join the chunk before the block, and the backend reads
        the text after it by itself. The marks after a block go with the block's
        chunk (:meth:`_add_block`). A block before the first text is a chunk of its
        own at ``sentence`` and ``clause`` size, and starts the next chunk at
        ``paragraph`` and ``none`` size. A chunk of bounded segments has one
        start and one end symbol. A chunk that gives no phonemes is not
        yielded.
        """
        for chunk in self._chunk_pieces(text, self._resolve(stages)):
            yield chunk.phonemes

    def phonemize(self, text: Text, stages: Optional[Stages] = None) -> List[List[str]]:
        """Phonemes of *text*, one list per chunk."""
        return list(self.phonemize_lazy(text, stages))

    def segments(self, text: Text, stages: Optional[Stages] = None,
                 join_sentences: bool = False) -> Iterator[Segment]:
        """The chunks of :meth:`phonemize_lazy` as :class:`~scriptconv.phonemizers.base.Segment`, with the backend's side streams.

        The streams stay in step with the symbols at every size: a word break
        that the frontend adds takes the values of the backend's
        :meth:`~scriptconv.phonemizers.base.BasePhonemizer.word_break`, and a
        clause symbol or a block's symbol takes 0. The symbols hold the clause
        symbols, so ``mark`` is ``None``. ``text`` is the staged source text of
        the chunk, with one space between two sentences where the text writes
        whitespace between them, or ``None`` where the frontend cannot say.

        With *join_sentences*, the bounded clauses of one sentence come as one
        segment, for a model that reads one sentence per call; see
        :func:`_join_bounded_sentences`.

        At the clause size, where a later clause can hold an unread run, a
        clause comes after the read of the next clause of its sentence. The
        wait never crosses the end of a sentence.
        """
        segments = (Segment(tuple(chunk.phonemes), None, chunk.ends_sentence,
                            {name: tuple(values) for name, values in chunk.streams.items()},
                            chunk.ends_paragraph, chunk.bounds is not None, text=chunk.text,
                            unread=chunk.unread)
                    for chunk in self._chunk_pieces(text, self._resolve(stages)))
        yield from _join_bounded_sentences(segments) if join_sentences else segments

    def phonemize_flat(self, text: Text, stages: Optional[Stages] = None) -> List[str]:
        """Phonemes of *text* as one list, for training: the ``none`` chunk.

        The sentences join by the rule of tts-punctuation, as
        :func:`~scriptconv.phonemizers.base.join_sentences` joins them, with a space only
        where the text writes whitespace between two sentences. Where two
        bounded segments join, the inner end and start symbols go.
        """
        stages = dataclasses.replace(self._resolve(stages), chunk=Chunk.SENTENCE)
        return _join(self._pieces(text, stages, clauses=False), self._space).closed(self._space).phonemes

    def prepare(self, text: Text, stages: Optional[Stages] = None) -> Union[str, List[Part]]:
        """*text* after the stages, for an engine that reads text, not phonemes.

        A ``str`` gives a ``str``: blocks stay as written, and the chunks stay joined as the text
        writes them. A sequence gives its parts: text parts side by side join, and each
        :class:`Phonemes` stays as it is. The stages read each piece of text between blocks without
        the whitespace at its edges, and that whitespace stays around the result.
        """
        stages = self._resolve(stages)
        parts = _normal_parts(parts_of(text) if isinstance(text, str) else text, keep_empty=True)
        for index in range(0, len(parts), 2):
            part = parts[index]
            if core := part.strip():
                start = len(part) - len(part.lstrip())
                parts[index] = (part[:start] + self._staged(core, stages)
                                + part[start + len(core):])
        if isinstance(text, str):
            return "".join(part if isinstance(part, str) else part.text for part in parts)
        return [part for part in parts if part != ""]

    @functools.cached_property
    def _normalizer_params(self) -> dict:
        """``params`` for :func:`spoken_normalizer` with the backend's
        :attr:`~scriptconv.phonemizers.base.BasePhonemizer.script_languages`. Another hook takes no params."""
        if not self.backend.script_languages:
            return {}
        try:
            from text2spoken import FrozenMap, NormalizationParams, normalize
        except ImportError:
            return {}
        if self.config.normalizer is not normalize:
            return {}
        return {"params": NormalizationParams(script_languages=FrozenMap(self.backend.script_languages))}

    def say_as(self, text: str, interpret_as: str, format: Optional[str] = None,
               detail: Optional[str] = None, lang: Optional[str] = None) -> str:
        """*text* in the form that an SSML ``say-as`` element names, as the normaliser hook reads it.

        The attributes go to the hook as ``say_as=text2spoken.SayAs(...)``, so the say-as reads with the params
        that the hook binds, as the rest of the text does. The hook runs even when the backend owns the
        ``normalize`` stage. A failed call follows the failure policy of the stages: the text as written, or
        :class:`StageError` in strict mode. With no hook, or without the ``normalize`` extra, the text comes back
        as written with one warning, in every mode, because the SSML must still speak.
        """
        stages = self._resolve(None)
        if lang:
            stages = dataclasses.replace(stages, lang=lang)
        try:
            from text2spoken import SayAs
        except ImportError:
            SayAs = None
        if self.config.normalizer is None or SayAs is None:
            LOG.warning("say-as %r for lang=%r needs the normaliser hook of the `normalize` extra "
                        "(`pip install scriptconv[normalize]`). The text reads as written.",
                        interpret_as, stages.lang)
            return text
        return self._stage("normalize", stages, self.config.normalizer, text, stages.lang,
                           say_as=SayAs(interpret_as=interpret_as, format=format, detail=detail),
                           **self._normalizer_params)

    def identity(self) -> PhonemizerIdentity:
        """What phonemizes this frontend's language, with :data:`FRONTEND_VERSION`.

        ``revision`` is the revision of the backend, then ``;keep_punctuation``
        when the frontend keeps punctuation, then one ``;<name>==V``
        for each name in ``text2spoken.distributions(lang)``, text2spoken first,
        when the normaliser is :func:`spoken_normalizer` and normalisation is
        on, then ``;<diacritizer>==V`` when the frontend diacritizes with the
        default model, then ``;<revision>`` of the corrections. It is
        ``None``, so a ``version`` difference shows, when scriptconv cannot vouch for a stage: another normaliser, a casing, a
        diacritizer model, a diacritizer that is not installed, or corrections
        with no revision. ``corrections`` names the corrections in every case.

        A backend that owns ``normalize`` (tugaphone for ``pt``) gets no
        text2spoken block from the frontend: its own revision covers the
        normaliser that it runs. For ``pt`` with tugaphone the frontend revision
        is the backend revision, plus ``;keep_punctuation`` when the frontend
        keeps punctuation. Thus the parts and their order depend on the backend.
        Compare the whole string; never parse it.
        """
        stages = self._resolve(None)
        identity = dataclasses.replace(self.backend.identity(self._backend_lang(stages.lang)),
                                       frontend=FRONTEND_VERSION)
        if self.config.corrections is not None:
            identity = dataclasses.replace(identity, corrections=self.config.corrections.revision or "")
        return dataclasses.replace(identity, revision=self._revision(identity.revision, stages))

    def _revision(self, backend_revision: Optional[str], stages: Stages) -> Optional[str]:
        """The revision of :meth:`identity`, from the backend's revision and the resolved *stages*."""
        if backend_revision is None or stages.casing is not None:
            return None
        revision = backend_revision
        if self.config.keep_punctuation:
            revision += ";keep_punctuation"
        if stages.normalize and self.config.normalizer is not None:
            try:
                from text2spoken import distributions, normalize
            except ImportError:
                return None
            if self.config.normalizer is not normalize:
                return None
            revision += "".join(f";{d}=={metadata.version(d)}" for d in distributions(stages.lang))
        if stages.diacritize:
            if stages.diacritizer_model is not None:
                return None
            package = _DIACRITIZER_PACKAGES.get(_diacritizer_family(stages.lang), (None,))[0]
            if package is None:
                return None
            distribution = package.replace("_", "-")
            try:
                revision += f";{distribution}=={metadata.version(distribution)}"
            except metadata.PackageNotFoundError:
                return None
        if self.config.corrections is not None:
            if self.config.corrections.revision is None:
                return None
            revision += f";{self.config.corrections.revision}"
        return revision

    def register(self, graph: ConversionGraph) -> None:
        """Add a ``text -> <alphabet>`` edge that runs :meth:`phonemize_lazy`.

        The edge gives one phoneme list per sentence, not a string, so it ends
        a route. A ``stages=`` routing context key passes to the call.
        """
        graph.register(Edge("text", self.config.alphabet.value,
                            lambda text, stages=None, **_: self.phonemize_lazy(text, stages)))

    def _resolve(self, stages: Optional[Stages]) -> Stages:
        """The stages of one call, with every value set.

        An explicit value of the call wins, then the frontend's own. The
        resolved ``normalize`` and ``diacritize`` are ``False`` when the
        backend owns the stage, and ``casing`` is ``None`` when it owns
        ``normalize``.
        """
        handed = self.backend.owned_stages
        own = self.config.stages
        if stages is None:
            stages = own
        lang = stages.lang or own.lang or self.config.lang
        normalize = stages.normalize if stages.normalize is not None else own.normalize
        enabled = stages.diacritize if stages.diacritize is not None else own.diacritize
        if enabled is None:
            from linguatag import lang_distance
            enabled = lang_distance(lang, "ar") <= _ARABIC_DISTANCE
        casing = stages.casing or own.casing
        if casing is not None and "normalize" in handed:
            if not self._casing_skipped:
                LOG.warning("%s normalises its own text, so the frontend applies no casing",
                            type(self.backend).__name__)
                self._casing_skipped = True
            casing = None
        return Stages(
            normalize=normalize is not False and "normalize" not in handed,
            diacritize=enabled and "diacritize" not in handed,
            diacritizer_model=stages.diacritizer_model or own.diacritizer_model,
            lang=lang,
            casing=casing,
            chunk=stages.chunk or own.chunk or Chunk.SENTENCE,
        )

    def _chunk_pieces(self, text: Text, stages: Stages) -> Iterator[_Piece]:
        """The chunks of :meth:`phonemize_lazy`, each with its streams."""
        if stages.chunk in (Chunk.SENTENCE, Chunk.CLAUSE):
            yield from (piece.closed(self._space) for piece in self._pieces(text, stages, stages.chunk == Chunk.CLAUSE)
                        if piece.phonemes)
            return
        paragraph: List[_Piece] = []
        for piece in self._pieces(text, stages, clauses=False):
            paragraph.append(piece)
            if stages.chunk == Chunk.PARAGRAPH and piece.ends_paragraph:
                if (joined := _join(paragraph, self._space)).phonemes:
                    yield joined.closed(self._space)
                paragraph = []
        if (joined := _join(paragraph, self._space)).phonemes:
            yield joined.closed(self._space)

    # --- phoneme parts ---
    def _pieces(self, text: Text, stages: Stages, clauses: bool) -> Iterator[_Piece]:
        """Steps 1 to 5: the sentences of *text*, or its clauses with *clauses*, with the blocks."""
        parts = _normal_parts(parts_of(text) if isinstance(text, str) else text)
        if len(parts) == 1:
            yield from self._text_pieces(parts[0], stages, clauses)
            return
        # each text after a part starts where the marks that the part writes end
        runs = [self._mark_run(part) if index and index % 2 == 0 else _MarkRun() for index, part in enumerate(parts)]
        reads = [self._text_pieces(part[len(found.run):] if found.symbols else part, stages, clauses)
                 if index % 2 == 0 else iter(()) for index, (part, found) in enumerate(zip(parts, runs))]
        # A block can extend the piece before it, so that piece is held until the next part is known.
        held = _Piece([])
        text_read, marks, gap = False, "", ""
        for index, part in enumerate(parts):
            if index % 2:
                if not text_read and held.bounds is None:
                    # a block before the first text has the bounds of the text after it
                    held.bounds = self._first_bounds(reads, index + 1)
                self._add_block(held, parts, index, runs[index + 1])
                # with no symbol for the run, the backend may write its marks in the text after it
                marks = "" if runs[index + 1].symbols else runs[index + 1].run.lstrip()
                continue
            after_block = index > 0
            for piece in reads[index]:
                if after_block:
                    # the piece that ends in a block ends a paragraph only at a blank line before the next word
                    held.ends_paragraph = bool(_PARAGRAPH_BREAK.search(gap + _WORDLESS_START.match(part)[0]))
                    after_block = False
                text_read = True
                if marks:
                    self._take_marks(held, piece, marks)
                    marks = ""
                    if not piece.phonemes:
                        continue
                if held.phonemes:
                    yield held
                held = piece
            # a text that gives no piece keeps its text, as written next to the part
            rest = part[len(runs[index].run):]
            if after_block and rest.strip() and held.text is not None:
                held.text += (" " if rest[0].isspace() else "") + rest.strip()
            gap = gap + part if after_block else part[len(part.rstrip()):]
        if held.phonemes:
            yield held

    def _add_block(self, held: _Piece, parts: List[Part], index: int, found: _MarkRun) -> None:
        """Append the part at *index* of *parts* to *held* as one word, with *found*, the marks after it."""
        block = parts[index]
        self._join_before(held, parts, index)
        if held.text is not None or not held.unread:
            written = "[[" + "".join(block.symbols) + "]]" if block.text is None else block.text
            held.text = " ".join(filter(None, (held.text, written))) + found.run
        held.add(block.symbols)
        if found.symbols:
            self._add_marks(held, parts, index, found)
        else:
            self._break_after(held, block, found.run, parts[index + 1])

    def _join_before(self, held: _Piece, parts: List[Part], index: int) -> None:
        """Drop a mark before the part that ends no clause, and add the word break of the text after the last word."""
        # a bounded piece that ends in a mark keeps what its backend wrote, and takes no break
        if not held.phonemes or (held.bounds is not None and held.ends_in_token):
            return
        before, space = parts[index - 1], list(self._space.phonemes)
        # where a sentence ends before the part, the two join as two sentences
        starts = held.ends_in_token and self._sentence_edges(parts, index)[0]
        found = _TRAILING_PUNCTUATION.search(before.rstrip())
        mark = _clause_mark(found.group()) if found else None
        if held.ends_in_token and not starts and held.phonemes[-1] == mark and (
                not before[-1:].isspace() or mark == "."):
            held.pop()
            held.ends_in_token = False
        # whitespace or a mark that ends a word, after the last word, is a word break
        tail = next((before[i:] for i in range(len(before), 0, -1) if before[i - 1].isalnum()), before)
        if (not starts and any(c.isspace() or c in _ENDS_WORD for c in tail)
                and held.phonemes and held.phonemes[-len(space):] != space):
            held.add(space, self._space.streams)

    def _add_marks(self, held: _Piece, parts: List[Part], index: int, found: _MarkRun) -> None:
        """Add the symbols of the marks. A clause symbol of the frontend's takes a word break where it is due."""
        held.add(found.symbols, found.streams)
        held.ends_in_token = True
        if found.streams is None and (found.symbols[0] in _PAUSE_PUNCTUATION or (
                any(c.isalnum() for c in parts[index + 1][len(found.run):])
                and not self._sentence_edges(parts, index)[1])):
            held.add(list(self._space.phonemes), self._space.streams)

    def _break_after(self, held: _Piece, block: Phonemes, run: str, after: str) -> None:
        """The word break after a part with no mark symbol: whitespace, punctuation or a clause-symbol ending."""
        # a bounded piece with no whitespace or mark after its part joins the next piece with no space
        held.ends_in_token = held.bounds is not None and not (after[:1].isspace() or run)
        gap, first = after[:len(after) - len(after.lstrip())], after[:1]
        spaced = "\n" not in gap if gap else (
            first and unicodedata.category(first)[0] in "PS" and not _is_closing_mark(first))
        # a part that ends in a clause symbol ends no sentence, so a word after it takes a word break
        token = held.bounds is None and self._keeps_punctuation() and block.symbols[-1] in _CLAUSE_TOKENS
        token = token and self.backend.remove_punctuation(after).strip()
        space = list(self._space.phonemes)
        if (spaced or token) and held.phonemes[-len(space):] != space:
            held.add(space, self._space.streams)

    def _mark_run(self, after: str) -> _MarkRun:
        """The run of marks that *after* starts with, also after whitespace, and its symbols, if any."""
        rest = after.lstrip()
        marks = self._leading_marks(rest)
        # after whitespace, the run is the part's only when it ends the word
        if marks and (rest == after or not rest[len(marks):len(marks) + 1].strip()):
            run = after[:len(after) - len(rest) + len(marks)]
            table = self.backend.mark_symbols(run)
            if table is not None and table.phonemes:
                return _MarkRun(run, table.phonemes, table.streams)
            mark = _clause_mark(marks) if self._keeps_punctuation() else None
            return _MarkRun(run, (mark,) if mark else ())
        return _MarkRun()

    @staticmethod
    def _sentence_edges(parts: List[Part], index: int) -> Tuple[bool, bool]:
        """Whether a sentence starts at the part at *index* of *parts*, and whether it ends after its marks."""
        before, after, previous, following = parts[index - 1], parts[index + 1], index > 1, index + 2 < len(parts)
        head = (_PART_WORD if previous else "") + before
        text, position = head + _PART_WORD + after + (_PART_WORD if following else ""), 0
        for sentence in _sentence_tokenize(text):
            start = text.index(sentence, position)
            position = start + len(sentence)
            if position > len(head):
                break
        word = len(head) - start
        starts = (previous or any(c.isalnum() for c in before)) and not any(c.isalnum() for c in sentence[:word])
        return starts, not any(c.isalnum() for c in sentence[word + len(_PART_WORD):])

    def _take_marks(self, held: _Piece, piece: _Piece, marks: str) -> None:
        """Move the symbols of *piece* that write the closing *marks*, and their text, to the end of *held*."""
        if piece.text is not None and piece.text.startswith(marks):
            rest = piece.text[len(marks):].lstrip()
            piece.text, piece.unread = rest, shifted_runs(piece.unread, len(rest) - len(piece.text))
        table = self.backend.mark_symbols(marks)
        writes = [set(s) <= set(marks) if table is None else s in table.phonemes for s in piece.phonemes]
        count = (writes + [False]).index(False)
        if not count:
            return
        space = list(self._space.phonemes)
        # the marks come before the word break that the whitespace in front of them gave
        if held.phonemes[-len(space):] == space:
            for _ in space:
                held.pop()
        held.add(piece.phonemes[:count], {name: values[:count] for name, values in piece.streams.items()})
        if piece.phonemes[count:count + len(space)] == space:
            count += len(space)
        for values in (piece.phonemes, *piece.streams.values()):
            del values[:count]
        held.ends_in_token = held.bounds is not None or (
            self._keeps_punctuation() and held.phonemes[-1] in _CLAUSE_TOKENS)

    @staticmethod
    def _leading_marks(text: str) -> str:
        """The run of closing marks at the start of *text*."""
        count = next((i for i, char in enumerate(text) if not _is_closing_mark(char)), len(text))
        return text[:count]

    @staticmethod
    def _first_bounds(reads: List[Iterator[_Piece]], start: int) -> Optional[Tuple[Segment, Segment]]:
        """The bounds of the first piece in the text parts from index *start* on. That piece stays in its part."""
        for index in range(start, len(reads), 2):
            first = next(reads[index], None)
            if first is not None:
                reads[index] = itertools.chain([first], reads[index])
                return first.bounds
        return None
    # --- end of phoneme parts ---

    def _text_pieces(self, text: str, stages: Stages, clauses: bool) -> Iterator[_Piece]:
        """Steps 2 to 5 on text with no block, one piece per sentence, or per clause with *clauses*."""
        if not text.strip():
            return
        if self.backend.reads_whole_text:
            yield from self._whole_text_read(text, stages, clauses)
            return
        # A backend that owns normalize reads the text with its own rules, so
        # it gets the sentences as written.
        text = self._read(text, stages)
        # A backend that overrides its output appends no clause symbol, so
        # its marks join as any other symbol.
        tokens = self.backend._keeps_punctuation()
        # where the last sentence that gave pieces ends in the text
        end: Optional[int] = None
        cursor = 0
        for sentences in self._sentences(text, stages):
            for number, sentence in enumerate(sentences, 1):
                start = text.find(sentence, cursor)
                cursor = start + len(sentence)
                for piece in self._sentence_pieces(sentence, stages, clauses, tokens,
                                                   ends_paragraph=number == len(sentences)):
                    # Only the first piece of a sentence follows the gap
                    # before it. The gap is read only for a sentence that
                    # gives pieces, so each character is read once.
                    if end != cursor:
                        word = start + _WORDLESS_START.match(sentence).end()
                        piece.spaced = end is None or bool(_WHITESPACE.search(text, end, word))
                        end = cursor
                    yield piece

    def _sentences(self, text: str, stages: Stages) -> List[List[str]]:
        """The sentences of each paragraph of *text*, as the backend cuts them (``split_sentences``)."""
        lang = self._backend_lang(stages.lang)
        return [self.backend.split_sentences(paragraph, lang) for paragraph in paragraphs(text) if paragraph.strip()]

    def _sentence_pieces(self, sentence: str, stages: Stages, clauses: bool, tokens: bool,
                         ends_paragraph: bool) -> Iterator[_Piece]:
        """Step 5 on one sentence of a backend that does not read whole text, one piece per sentence or clause.

        *tokens* tells whether the backend appends clause symbols.
        """
        texts = clause_texts(sentence) if clauses else [sentence]
        # The text and runs of the clauses that gave no piece, which the next clause, or the last one, carries.
        carried, carried_runs = "", ()
        held: List[_Piece] = []
        for index, part in enumerate(texts):
            if not part.strip():
                continue
            # A chunk never starts with a space, also for a backend that
            # keeps the spaces it reads.
            part = self._diacritize(part, stages).lstrip()
            unread = self._unread(part, stages)
            segments = self._corrected_segments(part, stages)
            read = [piece for piece in map(_Piece.of, segments) if piece.phonemes]
            self._check_read(part, [p for piece in read for p in piece.phonemes], stages)
            if not read:
                if unread:
                    carried_runs += shifted_runs(unread, len(carried) + 1 if carried else 0)
                    carried = f"{carried} {part.strip()}" if carried else part.strip()
                continue
            words_follow = clauses and any(c.isalnum() for c in "".join(texts[index + 1:]))
            for count, piece in enumerate(read, 1):
                piece.text = part.strip() if count == 1 else ""
                piece.unread = unread if count == 1 else ()
                if count == 1 and carried:
                    piece.unread = carried_runs + shifted_runs(unread, len(carried) + 1)
                    piece.text = f"{carried} {piece.text}"
                    carried, carried_runs = "", ()
                piece.ends_in_token = tokens and piece.phonemes[-1] in _CLAUSE_TOKENS
                if count == len(read):
                    if words_follow and piece.ends_in_token:
                        piece.add(self._space.phonemes, self._space.streams)
                    piece.ends_sentence = not words_follow
                    piece.ends_paragraph = ends_paragraph and not words_follow
            yield from held
            held = read
            if not self._may_carry(texts[index + 1:], stages):
                yield from held
                held = []
        if carried and held:
            first = held[0]
            first.unread += shifted_runs(carried_runs, len(first.text) + 1)
            first.text = f"{first.text} {carried}"
        yield from held

    def _corrected_segments(self, text: str, stages: Stages) -> Iterator[Segment]:
        """The backend's segments of *text*, with :attr:`FrontendConfig.corrections` before and after the engine."""
        lang = self._backend_lang(stages.lang)
        reader = self._reader(stages)
        if self.config.corrections is None:
            return reader.phonemize_segments(text, lang)
        return corrected_segments(self.config.corrections, text, self.backend.get_lang(lang),
                                  lambda respelled: reader.phonemize_segments(respelled, lang),
                                  lambda function, value: self._stage("respell", stages, function, value),
                                  lambda function, value: self._run_or_keep("correct", stages, function, value))

    def _whole_text_read(self, text: str, stages: Stages, clauses: bool) -> Iterator[_Piece]:
        """Steps 2 to 5 for a ``reads_whole_text`` backend, one piece per sentence, or per segment with *clauses*.

        Above :attr:`FrontendConfig.whole_text_limit` characters, the text is
        first cut at its paragraph breaks, and each cut ends a sentence and a
        paragraph. The backend reads each cut whole and reports its segments.
        """
        text = self._read(text, stages)
        cuts = self._whole_text_pieces(text)
        for cut in cuts:
            if not cut.strip():
                continue
            cut = self._diacritize(cut, stages)
            unread = self._unread(cut, stages)
            pieces: List[_Piece] = []
            sentence: List[_Piece] = []
            for segment in self._reader(stages).phonemize_segments(cut, self._backend_lang(stages.lang)):
                if segment.phonemes:
                    if sentence:
                        self._continue_sentence(sentence[-1])
                    sentence.append(self._segment_piece(segment))
                    if unread:
                        sentence[-1].unread, unread = unread, ()
                if sentence and segment.ends_sentence:
                    sentence[-1].ends_paragraph = segment.ends_paragraph
                    pieces += sentence if clauses else [_join(sentence, self._space)]
                    sentence = []
            if sentence:
                pieces += sentence if clauses else [_join(sentence, self._space)]
            if not pieces:
                self._check_read(cut, [], stages)
                continue
            if len(cuts) > 1:
                pieces[-1].ends_sentence = pieces[-1].ends_paragraph = True
            yield from pieces

    def _segment_piece(self, segment: Segment) -> _Piece:
        """*segment* with its clause symbol, when the frontend keeps punctuation.

        A bounded segment holds its marks, and its mark only tells that it
        ends in one.
        """
        piece = _Piece.of(segment)
        piece.text = segment.text
        if segment.bounded:
            piece.ends_in_token = segment.mark is not None
        elif self.backend.keep_punctuation and segment.mark is not None:
            piece.add([segment.mark])
            if segment.mark in _PAUSE_PUNCTUATION:
                piece.add(self._space.phonemes, self._space.streams)
            piece.ends_in_token = True
        return piece

    def _continue_sentence(self, piece: _Piece) -> None:
        """Mark *piece* as a clause that another clause of its sentence follows.

        A clause symbol that the frontend appended takes a space after it, as
        the text writes a space before the next word.
        """
        piece.ends_sentence = False
        if piece.ends_in_token and piece.bounds is None and piece.phonemes[-1] != self._space.phonemes[0]:
            piece.add(self._space.phonemes, self._space.streams)

    @staticmethod
    def _split(text: str, chunk: Chunk) -> List[str]:
        """*text* cut into chunks of the size *chunk*, for the diacritizer of :meth:`prepare`."""
        if chunk == Chunk.NONE:
            return [text]
        if chunk == Chunk.PARAGRAPH:
            return paragraphs(text)
        sentences = [sentence for paragraph in _paragraph_sentences(text) for sentence in paragraph]
        if chunk == Chunk.CLAUSE:
            return [clause for sentence in sentences for clause in clause_texts(sentence)]
        return sentences

    def _whole_text_pieces(self, text: str) -> List[str]:
        """*text* cut at its paragraph breaks when it is longer than :attr:`FrontendConfig.whole_text_limit`."""
        limit = self.config.whole_text_limit
        return [text] if limit is None or len(text) <= limit else paragraphs(text)

    def _keeps_punctuation(self) -> bool:
        """Whether the phonemes carry clause symbols."""
        return self.backend._keeps_punctuation() or (
            self.backend.reads_whole_text and self.backend.keep_punctuation)

    def _read(self, text: str, stages: Stages, hooked: bool = False) -> str:
        """Steps 2 and 3 on one piece of text: normalise, then apply casing.

        Without *hooked*, a backend that accepts ``normalize`` as a hook runs both steps instead.
        """
        if not hooked and "normalize" in self.backend.accepted_hooks:
            return text
        if stages.normalize and self.config.normalizer is not None:
            text = self._stage("normalize", stages, self.config.normalizer, text, stages.lang,
                               **self._normalizer_params)
        if stages.casing is not None:
            text = self._stage("casing", stages, stages.casing, text)
        return text

    def _diacritize(self, text: str, stages: Stages, hooked: bool = False) -> str:
        """Step 5 on one chunk, before the backend, or as the hook of a backend that accepts it with *hooked*."""
        if stages.diacritize and (hooked or "diacritize" not in self.backend.accepted_hooks):
            text = self._stage("diacritize", stages, diacritize, text, stages.lang,
                               diacritizer_model=stages.diacritizer_model)
        return text

    def _marks(self, text: str, stages: Stages) -> str:
        """Step 5 on *text* as a hook: the marks that the diacritizer adds, on the letters of *text*."""
        return _added_marks(text, self._diacritize(text, stages, hooked=True))

    def _staged(self, text: str, stages: Stages) -> str:
        """Steps 2 to 5 on one piece of text, with its chunks joined back as the text writes them."""
        text = self._read(text, stages, hooked=True)
        if not stages.diacritize:
            return text
        if self.backend.reads_whole_text:
            chunks = self._whole_text_pieces(text)
        else:
            chunks = self._split(text, stages.chunk)
        return "".join(gap + (self._diacritize(chunk, stages, hooked=True) if chunk.strip() else chunk)
                       for gap, chunk in with_gaps(text, chunks))

    def _stage(self, name: str, stages: Stages, function: Callable[..., str],
               text: str, *args, **kwargs) -> str:
        """*function* on *text* without the whitespace at its edges, with that whitespace put back around the result.

        Text of only whitespace goes through as it is. A failure is handled
        as :meth:`_run_or_keep` does, and a result that is no text is a failure.
        """
        start, end = len(text) - len(text.lstrip()), len(text.rstrip())
        if start == len(text):
            return text
        return self._run_or_keep(
            name, stages, lambda whole: whole[:start] + function(whole[start:end], *args, **kwargs) + whole[end:], text)

    def _run_or_keep(self, name: str, stages: Stages, function: Callable[[str], str], text: str) -> str:
        """*function* on the whole *text*. A failure continues with *text*, or raises in strict mode."""
        try:
            return function(text)
        except Exception as e:
            if self.config.strict:
                raise StageError(f"{name} failed for lang={stages.lang!r}: {e}") from e
            LOG.warning("%s failed for lang=%r: %s. The text continues without it.",
                        name, stages.lang, e)
            return text

    def _may_carry(self, rest: List[str], stages: Stages) -> bool:
        """Whether a later clause of the sentence can give a run that no piece carries, so the last piece waits."""
        text = "".join(rest)
        if not text.strip():
            return False
        return type(self.backend).unread is not BasePhonemizer.unread or bool(
            stages.normalize and self._normalizer_unread is not None and _UNREAD_CANDIDATE.search(text))

    @functools.cached_property
    def _normalizer_unread(self) -> Optional[Callable[..., tuple]]:
        """``text2spoken.unread`` when the normaliser is :func:`spoken_normalizer`, else ``None``."""
        try:
            from text2spoken import normalize, unread
        except ImportError:
            return None
        return unread if self.config.normalizer is normalize else None

    def _unread(self, text: str, stages: Stages) -> Tuple[UnreadRun, ...]:
        """The runs of the staged *text* that the normaliser leaves as written or the backend drops.

        A run that both report counts once, as the normaliser's. Raises :class:`UnreadTextError`
        for a run in strict mode.
        """
        runs = self._reader(stages).unread(text, self._backend_lang(stages.lang))
        if stages.normalize and self._normalizer_unread is not None and _UNREAD_CANDIDATE.search(text):
            found = tuple(UnreadRun(run.text, run.start, run.end, "normalizer")
                          for run in self._normalizer_unread(text, stages.lang, **self._normalizer_params))
            runs = tuple(sorted(found + tuple(run for run in runs if not any(
                run.start < other.end and other.start < run.end for other in found)),
                key=lambda run: run.start))
        if runs and self.config.strict:
            raise UnreadTextError(f"unread text {[run.text for run in runs]} (lang={stages.lang!r})",
                                  tuple(run.text for run in runs))
        return runs

    def _check_read(self, text: str, phonemes: List[str], stages: Stages) -> None:
        """Warn, or raise in strict mode, when text with letters or digits gave no phonemes."""
        if any(c.isalnum() for c in text) and not any(p.strip() for p in phonemes):
            message = f"no phonemes for {text!r} (lang={stages.lang!r})"
            if self.config.strict:
                raise UnreadTextError(message, (text,))
            LOG.warning(message)
