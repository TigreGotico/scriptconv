"""The two backends that need no engine: the graphemes of the text and its codepoints."""
import re
import unicodedata
from types import MappingProxyType
from typing import Callable, Literal, Mapping, Optional

from scriptconv.phonemizers.base import BasePhonemizer
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.marks import _between_letters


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
