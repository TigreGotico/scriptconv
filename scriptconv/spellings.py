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


def _is_mark(char: str) -> bool:
    return bool(char) and unicodedata.category(char).startswith("M")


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
        table = {_case_key(word): spelling for word, spelling in self.replacements.items()}
        words = "|".join(map(re.escape, sorted(self.replacements, key=len, reverse=True)))
        return re.compile(rf"(?<!\w)(?:{words})(?!\w)", re.IGNORECASE), table

    def apply(self, text: str) -> str:
        """Replace each whole word of the table in *text*, ignoring case, in one pass."""
        if not self.replacements:
            return text
        pattern, table = self._compiled

        def spelling(match: re.Match) -> str:
            # \w does not hold a combining mark, and a mark joins the letter before it
            if _is_mark(text[match.start() - 1:match.start()]) or _is_mark(text[match.end():match.end() + 1]):
                return match[0]
            return table.get(_case_key(match[0]), match[0])

        return pattern.sub(spelling, text)
