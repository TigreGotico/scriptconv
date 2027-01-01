# Fix the errors that scriptconv raises

<!-- agent-hint
covers: the errors that a user of the phonemizers and the frontend meets, the exact message of each, and what to do
source: scriptconv/phonemizers/errors.py (the error classes), scriptconv/phonemizers/base.py (match_lang), builtin.py, registry.py, en.py, g2pw.py, scriptconv/diacritics.py, scriptconv/frontend.py (_stage, _check_read)
generated: no
verify: python scripts/check_doc_page.py docs/troubleshooting.md
see: docs/offline.md, docs/backends.md, docs/frontend.md
-->

This page lists the errors that scriptconv raises when an engine is missing,
a language or an alphabet does not fit, a model is not available or a stage
fails. Each section shows the call that raises the error, the message, and the
step that fixes it.

## Example

A backend whose engine is not installed raises `ImportError`. The message
names the packages and the extra of scriptconv that installs them:

```python
import sys
from scriptconv.phonemizers import Phonemizer, get_phonemizer

sys.modules["dp"] = None    # as if deep-phonemizer is not installed
get_phonemizer(Phonemizer.DEEPPHONEMIZER)   # ImportError: deep-phonemizer and torch are required
del sys.modules["dp"]
```

```text
ImportError: deep-phonemizer and torch are required for the DeepPhonemizer phonemizer. Install them with 'pip install deep-phonemizer torch' (or 'pip install scriptconv[en-phonemizers]').
```

## Steps

1. Read the class of the error in the table.
2. Read the message. It names the language, the alphabet, the file or the extra.
3. Apply the fix of the section that the table names.

| Error | Base class | Means | Section |
| --- | --- | --- | --- |
| `ImportError` | `Exception` | An engine or a model package is not installed | [Missing extra](#missing-extra) |
| `UnsupportedLanguageError` | `FrontendError`, `ValueError` | The backend has no reading for the language | [Unknown language](#unknown-language) |
| `MissingLanguageError` | `ValueError` | The call gave no language | [Unknown language](#unknown-language) |
| `ValueError` | `Exception` | The backend cannot write the alphabet | [Alphabet mismatch](#alphabet-mismatch) |
| `ModelUnavailableError` | `FrontendError`, `ValueError` | A model file is not cached and cannot be fetched | [Model not available](#model-not-available) |
| `StageError` | `FrontendError`, `ValueError` | A stage failed in strict mode | [Strict mode](#strict-mode) |
| `UnreadTextError` | `FrontendError`, `ValueError` | Text with letters gave no phonemes in strict mode | [Strict mode](#strict-mode) |

## Missing extra

The engine of each backend is a package that an extra of scriptconv installs.
The class imports it when you first use it. The message ends with the pip
line, and the same extra works with `uv pip install --prerelease=allow`:

```bash
uv pip install --prerelease=allow "scriptconv[en-phonemizers]"
```

The extra of each backend is in the table of [backends.md](backends.md). The
diacritizers have extras too: `he`, `tashkeel`, `stress` and `pt`. A missing
Hebrew diacritizer raises this error:

```python
from scriptconv.diacritics import diacritize

sys.modules["phonikud_onnx"] = None    # as if phonikud-onnx is not installed
diacritize("שלום", "he", diacritizer_model="model.onnx")   # ImportError: Hebrew diacritization needs phonikud-onnx
del sys.modules["phonikud_onnx"]
```

```text
ImportError: Hebrew diacritization needs phonikud-onnx — install with `pip install scriptconv[he]`
```

From the command line, `python -m scriptconv phonemize` prints the message
after `error: ` and exits with status 1. A frontend with `strict=False` logs a
warning for a missing diacritizer and reads the text without marks. See
[diacritics.md](diacritics.md).

## Unknown language

`UnsupportedLanguageError` means that the backend has no reading for the tag.
The message names the tag. Some backends name what they read:

```python
from scriptconv.phonemizers import MissingLanguageError, UnsupportedLanguageError, phonemizer_for_lang

dizione = get_phonemizer(Phonemizer.DIZIONE)
dizione.phonemize_string("hello", "en-GB")   # UnsupportedLanguageError: unsupported language code: en-GB; dizione reads en-US only
dizione.phonemize_string("hello", "en")      # UnsupportedLanguageError: unsupported language code: en; dizione reads en-US only
```

A bare `en` is British English by the default-region rule, so a backend that
reads American English only refuses it. Give the full tag, `en-US`, or choose
a backend that reads the language: `phonemizer_for_lang(lang)` returns the
default one.

`MissingLanguageError` is a defect of the caller. No language reached the
backend: the tag was `None`, an empty string or `und`.

```python
phonemizer_for_lang("pt").phonemize_string("olá", "und")   # MissingLanguageError: no language provided to phonemize: 'und'
```

## Alphabet mismatch

A backend writes the alphabets that it declares. A call for another alphabet
raises `ValueError`, and the message lists the alphabets that the backend
supports:

```python
from scriptconv.phonemizers import Alphabet, phonemize

get_phonemizer(Phonemizer.G2PW)   # ValueError: G2PWPhonemizer cannot emit 'ipa'; supported alphabets are ['pinyin']
pinyin_backend = get_phonemizer(Phonemizer.G2PW, Alphabet.PINYIN)
```

When you ask for a language and an alphabet and no backend fits, the registry
raises `ValueError` too. Arabic never falls back to another backend, because
wrong phonemes are worse than none:

```python
phonemize("مرحبا", "ar", Alphabet.HANGUL)   # ValueError: no eligible phonemizer for 'ar' with alphabet 'hangul'
```

Choose an alphabet from the backend page. [phonemizers.md](phonemizers.md)
tells how the registry picks a backend.

## Model not available

`ModelUnavailableError` means that a model file is not in the cache and the
download failed or the network is off. The message names the file, its
revision and its sha256. [offline.md](offline.md) lists the files of each
backend and how to fetch them first. The remedy is one of these:

- Run the same call once with a network, so the cache fills.
- Set `HF_HOME`, `SCRIPTCONV_CACHE` or `XDG_CACHE_HOME` to the cache directory
  that holds the files.
- Pass a local file where the backend accepts one, for example `model=`.

## Strict mode

With `strict=False`, a frontend logs a warning and goes on when a stage fails
or when text gives no phonemes. With `strict=True`, the same cases raise an
error. A stage that raises gives `StageError`, and the original error is its
cause:

```python
from scriptconv.frontend import FrontendConfig, TextFrontend
from scriptconv.phonemizers import StageError, UnreadTextError

def failing(text, lang, **kwargs):
    raise RuntimeError("boom")

TextFrontend(FrontendConfig("pt", Phonemizer.GRAPHEMES, normalizer=failing)).phonemize("olá")   # [['o', 'l', 'á']]
TextFrontend(FrontendConfig("pt", Phonemizer.GRAPHEMES, normalizer=failing, strict=True)).phonemize("olá")   # StageError: normalize failed for lang='pt': boom
```

The first call logs this warning and gives the phonemes of the text as written:

```text
WARNING scriptconv.frontend: normalize failed for lang='pt': boom. The text continues without it.
```

Text with letters or digits that gives no phonemes raises `UnreadTextError`,
and its `unread` attribute holds the text. The example uses a backend that
drops the letters `a`, `b` and `c`:

```python
from scriptconv.phonemizers.base import GraphemePhonemizer

strict = TextFrontend(FrontendConfig("pt", Phonemizer.GRAPHEMES, strict=True), GraphemePhonemizer(drop_chars="abc"))
strict.phonemize("abc")   # UnreadTextError: no phonemes for 'abc' (lang='pt')
```

Without `strict`, the call gives `[]` and logs
`no phonemes for 'abc' (lang='pt')`. [frontend.md](frontend.md#failures) has the whole table.

---
[← Prev](cli.md) · [Home](index.md) · [Next →](reference.md)
