"""The corpus file."""
import dataclasses
import re
from pathlib import Path


CORPUS = Path(__file__).resolve().parent.parent.parent / "tests" / "differential" / "corpus.tsv"


@dataclasses.dataclass(frozen=True)
class Line:
    number: int
    lang: str
    text: str
    tags: tuple


_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8})|(.))")


def _unescape(match):
    code = match[1] or match[2]
    return chr(int(code, 16)) if code else {"n": "\n", "r": "\r", "t": "\t", "\\": "\\"}[match[3]]


def read_corpus(path):
    """The lines of a ``lang<TAB>text<TAB>tags`` file; ``#`` starts a comment line."""
    lines = []
    for number, row in enumerate(Path(path).read_text(encoding="utf-8").split("\n"), 1):
        if not row or row.startswith("#"):
            continue
        lang, text, *tags = row.split("\t")
        lines.append(Line(number, lang, _ESCAPE.sub(_unescape, text),
                          tuple(tags[0].split(",")) if tags else ()))
    return lines
