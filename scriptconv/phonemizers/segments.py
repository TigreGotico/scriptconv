"""What a backend gives for one stretch of text: the segment and the runs of text that it leaves unread."""
import dataclasses
import unicodedata
from typing import Container, Iterable, List, Mapping, Optional, Tuple

from scriptconv.scripts import char_script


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


def shifted_runs(runs: Iterable[UnreadRun], by: int) -> Tuple[UnreadRun, ...]:
    """*runs* moved by *by* characters, and the runs that start before 0 after the move dropped."""
    return tuple(dataclasses.replace(run, start=run.start + by, end=run.end + by)
                 for run in runs if run.start + by >= 0)


@dataclasses.dataclass(frozen=True)
class Segment:
    """One sentence or clause of a text that a backend reads whole.

    :meth:`~scriptconv.phonemizers.base.BasePhonemizer.phonemize_segments` yields these in reading order.
    """

    phonemes: Tuple[str, ...]
    """The output symbols, as :meth:`~scriptconv.phonemizers.base.BasePhonemizer.phonemize_lazy` yields them."""
    mark: Optional[str] = None
    """The clause symbol that ends the segment, a value of
    :data:`~scriptconv.phonemizers.marks.CLAUSE_PUNCTUATION`, or ``None``. The frontend appends it when it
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
    values, and a segment with no mark takes :meth:`~scriptconv.phonemizers.base.BasePhonemizer.word_break`."""
    text: Optional[str] = None
    """The text the backend read for the segment, after the frontend's text
    stages and without an appended clause mark; ``None`` when the backend cannot say."""
    unread: Tuple[UnreadRun, ...] = ()
    """The runs of :attr:`text` that reach the listener as nothing or as raw characters, in text order.
    When :attr:`text` is ``None``, as for a backend that reads whole text, ``start`` and ``end`` index the
    staged text of the cut that the run came from, and only ``text`` identifies it."""
