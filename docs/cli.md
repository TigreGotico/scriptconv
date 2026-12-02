# Use scriptconv from the command line

<!-- agent-hint
covers: every subcommand and flag of python -m scriptconv, with one real call each, and what the command prints on an error
source: scriptconv/__main__.py
generated: no
verify: python scripts/check_doc_page.py docs/cli.md
see: docs/graph.md, docs/conventions.md, docs/phonemizers.md
-->

The command `python -m scriptconv` runs the common functions of the library on
text that you give as an argument. It has 11 subcommands. Each one prints its
result on standard output, and an error prints `error: ` and the cause on
standard error and exits with status 1.

## Example

```console
$ python -m scriptconv detect "안녕하세요"
Hang
$ python -m scriptconv convert arpa ipa "HH AH0 L OW1"
həloʊ
$ python -m scriptconv phonemize pt "Olá mundo"
ɔˈla ˈmũdu
```

`python -m scriptconv` with no subcommand prints the help and exits with
status 1. Every subcommand takes `-h` and `--help`, which print its arguments.

## Subcommands

| Subcommand | Arguments | What it does |
| --- | --- | --- |
| `convert` | `src dst text` | Converts text between two notations or two nodes of the conversion graph |
| `detect` | `text` | Prints the ISO 15924 code of the dominant script |
| `distribution` | `text` | Prints the count of characters of each script |
| `direction` | `text` | Prints the base direction of the text, `ltr` or `rtl` |
| `decompose` | `text` | Splits Hangul syllables into jamo |
| `lang` | `code` | Prints the script of a language code |
| `strip` | `convention text` | Removes the decoration of an orthographic convention |
| `restyle` | `convention to text [--from STYLE]` | Rewrites text from one style of a convention to another |
| `conventions` | `[--script CODE]` | Lists the orthographic conventions |
| `route` | `src dst` | Prints the path of the conversion graph between two nodes |
| `phonemize` | `lang text [--phonemizer ID] [--alphabet A]` | Phonemizes text with the default backend of the language |

### convert

`convert` first tries `src` and `dst` as phoneme notations. When that fails,
it tries them as nodes of the default conversion graph, so any pair that
[graph.md](graph.md) can route works. A pair with no path prints the
notations and the nodes that exist.

```console
$ python -m scriptconv convert hira kana "こんにちは"
コンニチハ
$ python -m scriptconv convert arpa nosuch "x"
error: no conversion path 'arpa' -> 'nosuch'; reachable from 'arpa': cotovia, ipa, kirshenbaum, lexique, rfe, x-sampa (valid notations: ipa, arpa, x-sampa, buckwalter, arabic, lexique, kirshenbaum, cotovia, rfe, halabi, misaki; graph nodes: arabic, arpa, bopomofo, buckwalter, cangjie, cotovia, halabi, hangul, hanzi, hira, ipa, jamo, japanese, kana, kirshenbaum, lexique, misaki, pinyin, rfe, x-sampa)
```

### detect, distribution and direction

`detect` prints `(none)` for text with no letters. `distribution` prints one
line for each script, and `(no script-bearing characters)` when there is none.
`direction` prints `ltr` or `rtl`. See [scripts.md](scripts.md).

```console
$ python -m scriptconv detect "123"
(none)
$ python -m scriptconv distribution "Hello Привет"
  Cyrl: 6
  Latn: 5
$ python -m scriptconv direction "שלום"
rtl
```

### decompose and lang

`decompose` splits each Hangul syllable into its jamo. `lang` takes a BCP-47 or
ISO 639 code and prints `(unknown)` when the code has no script in the map.

```console
$ python -m scriptconv decompose "국민"
ㄱㅜㄱㅁㅣㄴ
$ python -m scriptconv lang pt-BR
Latn
$ python -m scriptconv lang xx
(unknown)
```

### conventions, strip and restyle

`conventions` lists each convention with its system, its scripts and its
styles. `--script` keeps the conventions of one script, and prints `(no
conventions registered for that script)` when there is none. `strip` removes the
decoration of a convention. `restyle` rewrites the text into the style `to`, and
`--from` names the style that the text has now. [conventions.md](conventions.md)
describes the conventions.

```console
$ python -m scriptconv conventions --script Arab
  tashkeel  scripts=Arab  styles=marked,none  — Arabic vocalization (harakat/tanwin/shadda/sukun)
  kashida  scripts=Arab  styles=marked,none  — Arabic justification elongation (tatweel)
  quranic-marks  scripts=Arab  styles=marked,none  — Quranic annotation signs
$ python -m scriptconv strip tashkeel "مُحَمَّد"
محمد
$ python -m scriptconv restyle pinyin-tone number "nǐ hǎo"
ni3 hao3
$ python -m scriptconv restyle pinyin-tone mark "ni3 hao3" --from number
nǐ hǎo
$ python -m scriptconv restyle tashkeel nosuch "x"
error: 'tashkeel' has styles ('marked', 'none'), not 'nosuch'
$ python -m scriptconv strip nosuch "x"
error: unknown convention 'nosuch'; known: jamo-form, kashida, niqqud, pinyin-tone, quranic-marks, tashkeel, teamim, wakachigaki
```

### route

`route` prints each edge of the cheapest path, with its flag, its cost and the
extra that it needs. It prints `(identity)` when the two nodes are the same.

```console
$ python -m scriptconv route halabi x-sampa
  halabi -> ipa  (lossy, cost 10)
  ipa -> x-sampa  (lossless, cost 1)
$ python -m scriptconv route ipa ipa
(identity)
$ python -m scriptconv route ipa nosuch
error: no conversion path 'ipa' -> 'nosuch'; reachable from 'ipa': arpa, cotovia, kirshenbaum, lexique, rfe, x-sampa
```

### phonemize

`phonemize` calls the module function `phonemize` with the default backend of
the language. `--phonemizer` takes the value of a `Phonemizer` member, which
[backends.md](backends.md) lists, and `--alphabet` takes the value of an
`Alphabet` member. The default alphabet is `ipa`. A missing extra and a wrong
value both print an error and exit with status 1.

```console
$ python -m scriptconv phonemize pt "Olá" --phonemizer graphemes --alphabet graphemes
olá
$ python -m scriptconv phonemize pt "x" --phonemizer nosuch
error: 'nosuch' is not a valid Phonemizer
$ python -m scriptconv phonemize pt "x" --alphabet nosuch
error: 'nosuch' is not a valid Alphabet
```

[troubleshooting.md](troubleshooting.md) shows the error of a missing extra.

---
[← Prev](extending.md) · [Home](index.md) · [Next →](troubleshooting.md)
