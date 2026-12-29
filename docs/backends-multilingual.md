# Backends for many languages

<!-- agent-hint
covers: the backends that read any language or many languages: the character backends, the engine wrappers, the data-driven backends and the models that need a local path
source: scriptconv/phonemizers/base.py, mul.py, goruut wrapper in scriptconv_copyleft, o2ipa.py, registry.py
generated: yes for the table between the family markers, by scripts/backend_table.py. Edit the registry or the family map and run the script, not the output
verify: python scripts/backend_table.py --check && python scripts/check_doc_page.py docs/backends-multilingual.md
see: docs/backends.md, docs/phonemizers.md, docs/offline.md
-->

This page lists the backends that do not belong to one language: the two that give characters, the wrappers of engines that cover many languages, and the data-driven backend that the registry uses for most languages.

```python
from scriptconv.phonemizers import Phonemizer, get_phonemizer

get_phonemizer(Phonemizer.GRAPHEMES).phonemize_string("Olá, Mundo!", "pt")  # 'olá, mundo!'
get_phonemizer(Phonemizer.UNICODE).phonemize("Olá", "pt")                   # [['O', 'l', 'a', '\u0301']]
```

## Backends

The table lists each backend of this family. [backends.md](backends.md) lists all of them.

<!-- family:start -->
| Backend | Class | Extra | Package | Since | Language default |
|---|---|---|---|---|---|
| `unicode` | `UnicodeCodepointPhonemizer` | `phonemizers` | scriptconv | 0.0.3a12 |  |
| `graphemes` | `GraphemePhonemizer` | `phonemizers` | scriptconv | 0.0.3a12 |  |
| `misaki` | `MisakiPhonemizer` | `misaki` | scriptconv-copyleft | 0.0.3a12 |  |
| `espeak` | `EspeakPhonemizer` | `espeak` | scriptconv-copyleft | 0.0.3a12 | `gl`, `ru` |
| `gruut` | `GruutPhonemizer` | `gruut` | scriptconv | 0.0.3a12 |  |
| `goruut` | `GoruutPhonemizer` | `goruut` | scriptconv | 0.0.3a12 |  |
| `epitran` | `EpitranPhonemizer` | `epitran` | scriptconv | 0.0.3a12 |  |
| `byt5` | `ByT5Phonemizer` | `byt5` | scriptconv | 0.0.3a12 |  |
| `charsiu` | `CharsiuPhonemizer` | `byt5` | scriptconv | 0.0.3a12 |  |
| `transphone` | `TransphonePhonemizer` | `transphone` | scriptconv-copyleft | 0.0.3a12 |  |
| `phonetisaurus` | `PhonetisaurusPhonemizer` | `phonetisaurus` | scriptconv | 0.0.4a31 |  |
| `pawp` | `PawpPhonemizer` | `espeak` | scriptconv-copyleft | 0.0.4a193 |  |
| `orthography2ipa` | `Orthography2IPAPhonemizer` | `o2i` | scriptconv | 0.0.3a12 | `gl`, `ru` |
<!-- family:end -->

## Output of each backend

| Backend | Output |
| --- | --- |
| `unicode` | The codepoints of the text in a Unicode normal form, NFD by default, so an accent is its own symbol (`UnicodeCodepointPhonemizer`), with no extra |
| `graphemes` | The normalised characters (`GraphemePhonemizer`), with no extra |
| `pawp` | Nepali and English IPA of the PAWP-TTS frontend, from its lexicons with an espeak-ng fallback for English, in the `espeak` extra. `phonemize_tokens` also returns the language, stress and boundary flags of each token |
| `byt5`, `charsiu` | Phonemes from a local ONNX model that the caller supplies with `model=` |

## Character backends

`GraphemePhonemizer` keeps a hyphen between two letters as part of the word.
It takes its character rules as keyword arguments, so a voice can match the
text it trained on. `lowercase`, `in_word_chars`, `replace_chars` and
`drop_chars` each replace the class default when they are given, and the
identity revision then holds them. A voice whose training text had no hyphen
in a word sets `in_word_chars=""`, and every hyphen becomes a space:

```python
from scriptconv.phonemizers.base import GraphemePhonemizer

GraphemePhonemizer().phonemize_string("Ela mora em Vila-Real.", "pt")  # 'ela mora em vila-real.'
GraphemePhonemizer(in_word_chars="").phonemize_string("Ela mora em Vila-Real.", "pt")  # 'ela mora em vila real.'
```

## ByT5 and Charsiu models

ByT5 and Charsiu run large ONNX models under their own licences. They need
local paths, `model=` and `tokenizer_config=`, and raise at once when the
files are not there. scriptconv never downloads them: the caller downloads
and caches the files, and the class constants name where the published models
are.

## orthography2ipa and word readings

`Orthography2IPAPhonemizer` reads a word readings file when `model=` gives
its path. The file holds the readings of one voice: the words that the voice
was trained on. The language of the file then reads with the file, and with no
packaged lexicon and no packaged fragments. Each other language reads as it
does without the file.

```python
import json
import tempfile
from pathlib import Path

from scriptconv.phonemizers import Phonemizer, get_phonemizer

path = Path(tempfile.mkdtemp()) / "pronunciation.json"
path.write_text(json.dumps({"language": "nl-NL", "lexicon": {"fiets": "ˈfiːts"}}), encoding="utf-8")
backend = get_phonemizer(Phonemizer.ORTHOGRAPHY2IPA, model=str(path))
backend.phonemize_string("fiets", "nl-NL")  # 'ˈfiːts'
```

The file is a JSON object with these keys:

| Key | Value | Use |
|---|---|---|
| `language` | a language tag | The language that reads with the file. This key is necessary. |
| `stress` | field names of the stress spec, each with its value | Each field replaces the field of the language spec. |
| `exceptions` | word to IPA | The entries go before the word exceptions of the language spec. |
| `lexicon` | word to IPA | The word list of the engine. |

A word that is in no list reads by the rules of the language.

The `revision` of the language of the file ends in `;o2i-readings==` and a hash of the
entries of the file, and it does not name `o2i-lexicons`. See [identity](identity.md).

## goruut and stress marks

`GoruutPhonemizer` removes the stress marks of the `STRESS_LANGS` languages,
the combining acute (U+0301) and grave (U+0300), before it calls goruut. It
uses `strip_diacritics`, so precomposed letters such as й, ё and ā stay.

goruut has no key that turns these marks into a stress symbol. In goruut
v0.8.0, the maps in `dicts/<lang>/language.json` for Russian, Bulgarian,
Macedonian, Kazakh, Armenian, Georgian, Slovene and Latvian have no key with
an acute or a grave. The Ukrainian map has one acute key and the Belarusian
map has three. Each gives a vowel without a stress symbol, for example `і́`
gives `ʲi`.

A stress mark that goruut does not map stays in the source script inside the
IPA, or moves the vowel to the front of the word. So with goruut, the stress
marks that `diacritize` adds for these languages have no effect.

Arabic tashkeel and Hebrew niqqud reach goruut unchanged, because goruut
reads them. In goruut v0.8.0, `dicts/arabic/language.json` has 154 keys with
tashkeel (U+064B to U+0652), and `dicts/hebrew3/language.json`, which goruut
uses for Hebrew, has 69 keys with niqqud. goruut reads `ثُبُوتٌ` as `θubuːt`
and the bare `ثبوت` as `fbuːt`. goruut does not map every letter and mark
pair, so some marked words keep an Arabic or Hebrew letter in the IPA.

---
[← Prev](backends.md) · [Home](index.md) · [Next →](backends-english.md)
