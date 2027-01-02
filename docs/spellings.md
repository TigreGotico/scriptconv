# Spellings, a text step

<!-- agent-hint
covers: the Spellings text step: the file format, the directory rule and how apply replaces words
source: scriptconv/spellings.py
generated: no
verify: python scripts/check_doc_page.py docs/spellings.md
see: docs/stack.md, docs/reference.md
-->

A voice can read a name, a brand or a place wrong. `Spellings` is a table that
gives such a word another spelling. `apply` writes that spelling into the text
before the phonemizer reads it. scriptconv ships no table: the caller gives the
words, a file or a directory. A TTS engine gives the directory.

## Example

```python
import pathlib, tempfile
from scriptconv import Spellings

folder = pathlib.Path(tempfile.mkdtemp())
_ = (folder / "fr.txt").write_text("# names\nThalovant: Talovant\nd'accord: dakor\n", encoding="utf-8")

spellings = Spellings.from_dir(folder, "fr-CA")
spellings.apply("Bonjour THALOVANT, d'accord?")           # 'Bonjour Talovant, dakor?'
Spellings({"cat": "dog", "dog": "cow"}).apply("cat dog")  # 'dog cow'
```

## The file

A file is UTF-8, with or without a byte order mark. Each line holds one row,
`word: spelling`. The first `:` of the line separates the word from the
spelling. The reader skips blank lines and lines that start with `#`. It skips
a line with no `:` or with no word, and logs a warning.

`Spellings.from_path(path)` reads one file. The field `replacements` holds the
words as the file writes them.

## The directory

`Spellings.from_dir(directory, lang)` reads the `<lang>.txt` files of a
directory:

1. the file of the primary language, such as `fr.txt`,
2. then the file of the full tag, such as `fr-CA.txt`.

For each of the two, it tries the name as given and then the name in lower
case. `_` in the tag counts as `-`. The full tag wins over the primary
language: a word of the second file replaces each word of the first file that
differs from it only in case. The reader skips a file that is not UTF-8 and logs
a warning. A directory with no file for the language, or a directory that does
not exist, gives an empty table.

A language tag has parts of ASCII letters and digits, with one `-` between two
parts: `fr`, `es-419`, `zh-Hant-TW`. For another value, such as `pt_BR.UTF-8`,
`fr-` or `../fr`, the reader reads no file, gives an empty table and logs a
warning. So the reader never leaves the directory.

## The replacement

`apply(text)` replaces each whole word of the table, and ignores case.

- **The longest word wins.** With the rows `New` and `New York`, the text
  `New York` takes the row `New York`.
- **One pass.** A spelling is not matched again. In the example above, `cat`
  gives `dog`, and the row `dog` does not change that `dog`.
- **Whole words.** No letter, digit, `_`, combining mark, joiner or soft hyphen
  can touch the match, and no skin tone modifier can follow it.
  So `cab` does not match inside `cabin`. A word with punctuation in it or at
  its edge, such as `C++`, `St.` or `AT&T`, does match. When the longest word
  does not apply at a place, a shorter word of the table applies there.
- **Text with no spaces.** In Chinese, Japanese or Thai text a word touches the
  letters around it, so a table word matches only between spaces or punctuation.

The spelling is literal text: `\1` stays `\1`. Of two rows whose words differ
only in case, the later one wins. An empty spelling removes the word. A row
with an empty word replaces nothing.

A table is built once. `apply` keeps its pattern after the first call, so do
not change `replacements` after that: make a new `Spellings`.

The step does not normalise text. A table word in one Unicode form (NFC or NFD)
does not match the other form. A combining mark is part of the word of its
letter, and so is a joiner (ZWNJ, ZWJ, word joiner) or a soft hyphen. So the row `cafe` does not match
an NFD `café`, and the row `क` does not match inside `का`. A skin tone modifier is part of the emoji
before it. A zero width space ends a word. Where Python ignores case between two characters that `casefold()`
keeps apart, such as `i` and `İ`, the text stays as written.

`from_path` raises `FileNotFoundError` for a file that does not exist and
`UnicodeDecodeError` for a file that is not UTF-8.

---
[← Prev](diacritics.md) · [Home](index.md) · [Next →](identity.md)
