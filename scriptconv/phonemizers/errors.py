"""The errors of the phonemizers and of the frontend."""
from typing import Tuple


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


class MissingLanguageError(ValueError):
    """No language reached :meth:`~scriptconv.phonemizers.base.BasePhonemizer.match_lang`: the target was ``None``, ``""`` or ``"und"``.

    This is a defect of the caller, not a language the backend lacks.
    """
