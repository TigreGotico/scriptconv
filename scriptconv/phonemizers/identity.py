"""The record of what produced a phoneme sequence."""
import dataclasses
from typing import Optional, Tuple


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
    casing, a diacritizer of an unknown distribution or model, or corrections
    with no revision."""
    frontend: Optional[int] = None
    """The version of the stage order of :class:`~scriptconv.frontend.TextFrontend`.
    ``None`` for a backend called directly."""
    corrections: Optional[str] = None
    """The revision of the :class:`~scriptconv.frontend.Corrections` of the frontend, ``""`` when they have none.
    ``None`` when nothing corrects the engine. It tells corrected phonemes from others also when
    :attr:`revision` is ``None``."""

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
