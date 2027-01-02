"""A text as parts: written text, and :class:`Phonemes` that no stage reads."""
import dataclasses
from typing import Dict, List, Optional, Sequence, Tuple, Union


@dataclasses.dataclass(frozen=True)
class Phonemes:
    """Phoneme symbols that reach the output as given: no stage reads them.

    ``text`` is what :attr:`~scriptconv.phonemizers.base.Segment.text` shows for the part.
    ``None`` shows the symbols in double brackets. An empty string is no symbol.
    """
    symbols: Tuple[str, ...]
    text: Optional[str] = dataclasses.field(default=None, compare=False)

    def __post_init__(self):
        symbols = tuple(s for s in self.symbols if s != "")
        if None in symbols:
            raise TypeError("a phoneme symbol is None")
        object.__setattr__(self, "symbols", symbols)


Part = Union[str, Phonemes]
Text = Union[str, Sequence[Part]]


def parts_of(text: str) -> List[Part]:
    """*text* as parts: its written text, and each ``[[...]]`` block as :class:`Phonemes`."""
    parts: List[Part] = []
    made: Dict[str, Phonemes] = {}  # equal blocks are one object
    for index, piece in enumerate(_split_blocks(text)):
        if index % 2:
            if piece not in made:
                made[piece] = Phonemes(tuple(piece[2:-2].strip()), text=piece)
            parts.append(made[piece])
        elif piece:
            parts.append(piece)
    return parts


def _split_blocks(text: str) -> List[str]:
    r"""*text* split around its inline blocks, with text at even indices and blocks at odd ones.

    The result is that of ``re.split(r"(\[\[.*?\]\])", text)``: a block is the
    shortest ``[[...]]`` on one line. The scan is linear. An ``[[`` with no
    ``]]`` after it on its line opens no block, and no later ``[[`` on that
    line can either, so the scan goes on at the next line.
    """
    parts = []
    start = search = 0
    line_end = -1
    while (opening := text.find("[[", search)) != -1:
        if opening > line_end:
            line_end = text.find("\n", opening)
            if line_end == -1:
                line_end = len(text)
        closing = text.find("]]", opening + 2, line_end)
        if closing == -1:
            search = line_end
            continue
        parts += [text[start:opening], text[opening:closing + 2]]
        start = search = closing + 2
    parts.append(text[start:])
    return parts


def _normal_parts(parts: Sequence[Part], keep_empty: bool = False) -> List[Part]:
    """*parts* with text at the even indices and a :class:`Phonemes` at each odd index.

    Text parts side by side join into one. A ``Phonemes`` with no symbol goes, unless *keep_empty*.
    A part of another type raises ``TypeError``.
    """
    normal: List[Part] = []
    texts: List[str] = []
    for part in parts:
        if isinstance(part, str):
            texts.append(part)
        elif not isinstance(part, Phonemes):
            raise TypeError(f"a part is a str or Phonemes, not {part!r}")
        elif part.symbols or keep_empty:
            normal += ["".join(texts), part]
            texts = []
    normal.append("".join(texts))
    return normal
