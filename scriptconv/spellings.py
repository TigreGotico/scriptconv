"""Spellings: a text step that replaces words with the spellings of a table.

A table gives a word that a voice reads wrong another spelling, before the
phonemizer reads the text. scriptconv ships no table.
"""
import logging
import os
import re
import unicodedata
from dataclasses import dataclass
from functools import cached_property
from typing import Mapping, Union

LOG = logging.getLogger(__name__)

__all__ = ["Spellings"]


def _case_key(word: str) -> tuple:
    # IGNORECASE matches one character with one character, and casefold() alone joins "straße" and "strasse"
    return len(word), word.casefold()


_LANG_TAG = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


def _joins_word(char: str) -> bool:
    """A combining mark, a joiner (ZWNJ, ZWJ, word joiner) or a soft hyphen: \\w holds none, and each is inside a word."""
    return bool(char) and (char in "\u200c\u200d\u2060\u00ad" or unicodedata.category(char).startswith("M"))


def _continues_word(char: str) -> bool:
    # a skin tone modifier (U+1F3FB to U+1F3FF) belongs to the emoji before it
    return bool(char) and (char.isalnum() or char == "_" or _joins_word(char) or "\U0001f3fb" <= char <= "\U0001f3ff")


@dataclass(frozen=True)
class Spellings:
    """A table of words and the spelling that replaces each one."""

    replacements: Mapping[str, str]

    @classmethod
    def from_path(cls, path: Union[str, os.PathLike]) -> "Spellings":
        """Read a UTF-8 file with one ``word: spelling`` row on each line."""
        replacements = {}
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().split("\n")
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            word, colon, spelling = line.partition(":")
            word = word.strip()
            if not colon or not word:
                LOG.warning("Skipping malformed spelling line in %s: %r", path, line)
                continue
            replacements.pop(word, None)  # a repeated word counts at its last row
            replacements[word] = spelling.strip()
        return cls(replacements)

    @classmethod
    def from_dir(cls, directory: Union[str, os.PathLike], lang: str) -> "Spellings":
        """The table of *lang* from the ``<lang>.txt`` files of *directory*.

        The rows of the full tag replace those of the primary language. With no file, the table is empty.
        """
        tag = lang.replace("_", "-")
        rows = {}
        if not _LANG_TAG.fullmatch(tag):  # a name with a path separator or a drive leaves the directory
            LOG.warning("No spellings file is read for %r: it is not a language tag", lang)
            return cls(rows)
        for name in dict.fromkeys((tag.split("-")[0], tag)):
            for candidate in dict.fromkeys((name, name.lower())):
                path = os.path.join(directory, f"{candidate}.txt")
                if not os.path.isfile(path):
                    continue
                try:
                    table = cls.from_path(path).replacements
                except UnicodeDecodeError as e:
                    LOG.warning("Skipping spellings file that is not UTF-8: %s (%s)", path, e)
                    break
                rows.update((_case_key(word), (word, spelling)) for word, spelling in table.items())
                break
        return cls(dict(rows.values()))

    @cached_property
    def _compiled(self) -> tuple:
        table = {_case_key(word): spelling for word, spelling in self.replacements.items() if word}
        words = "|".join(map(re.escape, sorted(filter(None, self.replacements), key=len, reverse=True)))
        return re.compile(rf"(?<!\w)(?:{words})(?!\w)", re.IGNORECASE), table

    def apply(self, text: str) -> str:
        """Replace each whole word of the table in *text*, ignoring case, in one pass."""
        pattern, table = self._compiled if self.replacements else (None, None)
        if not table:
            return text
        pieces, copied, pos = [], 0, 0
        while (match := pattern.search(text, pos)) is not None:
            start, spelling = match.start(), None
            if not _joins_word(text[start - 1:start]):
                # IGNORECASE joins characters that casefold() keeps apart, so a match can have no row.
                # The pattern gives the longest word first: a shorter word at the same place comes next.
                while match is not None:
                    end = match.end()
                    if not _continues_word(text[end:end + 1]):
                        spelling = table.get(_case_key(match[0]))
                        if spelling is not None:
                            break
                    match = pattern.match(text, start, end - 1)
            if spelling is None:
                pos = start + 1
                continue
            pieces += (text[copied:start], spelling)
            copied = pos = end
        pieces.append(text[copied:])
        return "".join(pieces)
