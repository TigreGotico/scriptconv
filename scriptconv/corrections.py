"""The corrections of what an engine misreads, which :class:`~scriptconv.frontend.TextFrontend` runs around it."""
import dataclasses
from importlib import metadata
from typing import Callable, Iterable, Iterator, Optional

from scriptconv.phonemizers.segments import Segment


@dataclasses.dataclass(frozen=True)
class Corrections:
    """Corrections of what one engine misreads, around a backend that stays as its upstream is.

    An engine can misread a word, a homograph or a liaison. The backend gives
    the phonemes of the engine, as a voice learned them. So the corrections
    are a step of the frontend, and a caller that sets none gets the engine's
    own output. They must keep to the phoneme inventory of the engine.
    """

    respell: Optional[Callable[[str, str], str]] = None
    """A ``(text, voice) -> str`` function. It spells the text so that the
    engine reads it right. Only the engine sees the result:
    :attr:`~scriptconv.phonemizers.base.Segment.text` keeps the text as staged.
    *voice* is the name that the backend gives to the language."""
    correct: Optional[Callable[[str, str, str], str]] = None
    """A ``(text, phonemes, voice) -> str`` function, for what no spelling can
    fix, such as a stress. *text* is the respelled text, and *phonemes* the
    joined symbols of one segment, with its clause symbols and the space after
    a mark that ends it. A spelling can bring a sentence break, and *text* then
    covers more than *phonemes*, so do not match the two word by word. It must
    return one character per symbol. A segment with side streams, or with a
    symbol of several characters, is not corrected."""
    revision: Optional[str] = None
    """What :meth:`~scriptconv.frontend.TextFrontend.identity` names, such as ``package==1.0``.
    ``None`` makes the revision of the frontend ``None``."""


def espeak_corrections() -> Corrections:
    """The corrections for the espeak backend, for :attr:`~scriptconv.frontend.FrontendConfig.corrections`.

    They come from ``scriptconv-copyleft``, because their word lists have a
    copyleft licence.

    Raises:
        ImportError: If ``scriptconv-copyleft`` is not installed, or is a version without them.
    """
    try:
        from scriptconv_copyleft import espeak_corrections as corrections
    except ImportError as e:
        raise ImportError("the espeak corrections need scriptconv-copyleft — install with "
                          "`pip install scriptconv-copyleft`") from e
    return Corrections(corrections.respell, corrections.correct,
                       f"scriptconv-copyleft-corrections=={metadata.version('scriptconv-copyleft')}")


def corrected_segments(corrections: Corrections, text: str, voice: str,
                       read: Callable[[str], Iterable[Segment]],
                       run_respell: Callable[[Callable[[str], str], str], str],
                       run_correct: Callable[[Callable[[str], str], str], str]) -> Iterator[Segment]:
    """The segments that *read* gives for *text*, with *corrections* before and after the engine.

    *voice* is the name that the backend gives to the language. *run_respell*
    and *run_correct* take the function of the step and its text, and apply the
    failure policy of the frontend. *run_correct* must give the function the
    whole text, because a segment can end in a clause symbol and a space.
    """
    if corrections.respell is not None:
        text = run_respell(lambda written: corrections.respell(written, voice), text)

    def correct(found: str) -> str:
        corrected = corrections.correct(text, found, voice)
        if not isinstance(corrected, str):
            raise TypeError(f"correct must return str, not {type(corrected).__name__}")
        return corrected

    for segment in read(text):
        if (corrections.correct is not None and not segment.streams
                and all(len(symbol) == 1 for symbol in segment.phonemes)):
            phonemes = "".join(segment.phonemes)
            if not phonemes.strip():
                yield segment
                continue
            corrected = run_correct(correct, phonemes)
            if corrected != phonemes:
                segment = dataclasses.replace(segment, phonemes=tuple(corrected))
        yield segment
