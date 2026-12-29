# What produced the phonemes, `identity`

<!-- agent-hint
covers: what identity(lang) returns, how the revision string is built, what changes it, and how to compare two identities
source: scriptconv/phonemizers/base.py (PhonemizerIdentity, identity, _engine_revision), scriptconv/phonemizers/dizione.py, pt.py, mul.py, scriptconv/frontend.py (FRONTEND_VERSION, TextFrontend.identity)
generated: no
verify: python scripts/check_doc_page.py docs/identity.md
see: docs/frontend.md, docs/phonemizers.md, docs/offline.md
-->

A voice or a dataset stores the identity of the backend that made its phonemes.
Later, the stored value tells whether the installed backend still gives the same
phonemes. `identity(lang)` returns that value, and its `revision` field is a
string of version numbers. This page tells what the string holds, what changes it
and how to compare two of them.

## Example

```python
from scriptconv.phonemizers import phonemizer_for_lang

identity = phonemizer_for_lang("es-CO").identity("es-CO")
identity.backend                                        # 'orthography2ipa'
identity.lang                                           # 'es-CO'
[part.split("==")[0] for part in identity.revision.split(";")]   # ['scriptconv', 'orthography2ipa', 'o2i-lexicons']

from scriptconv.phonemizers import Phonemizer, get_phonemizer

get_phonemizer(Phonemizer.DIZIONE).identity("en-US").backend   # 'dizione'
```

The full values of three backends, from one install. The default backend of
`en-US` is orthography2ipa, so the dizione row comes from
`get_phonemizer(Phonemizer.DIZIONE)`:

```text
pt-PT  tugaphone       scriptconv==<version>;tugaphone==3.5.3a2;bifonia==0.9.5a1;desacordo_ortografico==0.3.46a2;linguatag==0.22.1a1;o2i-lexicons==0.7.22a2;orthography2ipa==7.131.4a4;packaging==26.4;silabificador==2.1.16a1;text2spoken==0.0.2a203;tugalex==3.0.0a1
es-CO  orthography2ipa scriptconv==<version>;orthography2ipa==7.131.4a4;o2i-lexicons==0.7.22a2
en-US  dizione         scriptconv==<version>
```

The version numbers depend on the install. The structure does not: each part
is `name==version`, and the parts join with `;`. In this page, `<version>` stands
for the installed version of scriptconv.

## The fields

`identity(lang)` returns a frozen `PhonemizerIdentity`:

| Field | Holds |
| --- | --- |
| `backend` | The registry name, such as `tugaphone` |
| `distribution` | The package that holds the engine, such as `tugaphone`. A backend written in scriptconv names `scriptconv` |
| `version` | The installed version of that package. For espeak, the version of the espeak-ng binary |
| `lang` | The language that the backend resolved for the tag, such as `pt-PT-x-porto` |
| `revision` | The versions of every distribution that gives the phonemes, or `None` |
| `frontend` | The version of the stage order of `TextFrontend`. `None` for a backend called directly |

`identity` raises `ImportError` when the engine is not installed. It is the
same `ImportError` that `phonemize()` raises, with the same text. It raises
`UnsupportedLanguageError` when the backend does not read the language.

## What the revision holds

The `revision` is a version string. It lists each distribution that gives the
phonemes, with its installed version, in this form:

```text
scriptconv==X;<sister package>==S;<engine>==Y;<data>==Z
```

`scriptconv` comes first, then the sister package that holds the backend
(`scriptconv-copyleft` or `scriptconv-nonfree`), then the engine distribution
(`engine_distribution`), then the data distributions of the class attribute
`revision_distributions`. A name appears once. For `espeak` the engine version
is the version of the espeak-ng binary. A backend written in scriptconv has
the string `scriptconv==X`.

`revision_distributions` names the packages besides the engine whose data
changes the phonemes:

| Backend | Data distributions |
| --- | --- |
| `orthography2ipa`, `mwl_phonemizer`, `barranquenho` | `o2i-lexicons` |
| `euskaphone` | `orthography2ipa`, `text2spoken` |
| `gruut` | the language pack of the lect, `gruut-lang-fr` for `fr` |

`tugaphone` names its own distributions: its part of the string is the value
of `tugaphone.revision(lect)`, so the string is `scriptconv==X;` and that value.

A data distribution that is not installed stays out of the string. An engine
that is not installed raises `ImportError`.

When the backend reads the clause mark in the language (`clause_mark_langs`,
see [phonemizers.md](phonemizers.md#the-contract)), the string ends in
`;clause_mark`. The backend then gets text that the earlier string did not
give it, so a voice that stored the earlier string sees the change.

Apart from `;clause_mark` and the parts that hash user data, the `revision` is made of
version strings. It never hashes code. It hashes user data in three cases. Two are in
`dizione`, and each adds a part, in this order:

- `data_dir=` names a directory other than the shipped one: the string gets
  `;dizione-data==` and the first 12 hexadecimal digits of the sha256 over the
  name, the length and the bytes of each top-level file in that directory.
- Pronunciation overrides take effect, from `overrides=` or from
  `DIZIONE_OVERRIDES`: the string gets `;dizione-overrides==` and the first 12
  hexadecimal digits of the sha256 of the override entries. The same entries
  give the same value from a mapping or from a file at any path.

The third case is the word readings file of `orthography2ipa`. For the language of
the file, the string gets `;o2i-readings==` and the first 12 hexadecimal digits of the
sha256 of the entries of the file, and it does not name `o2i-lexicons`. The same
entries give the same value from a file at any path. See
[word readings](backends-multilingual.md#orthography2ipa-and-word-readings).

```python
from scriptconv.phonemizers.dizione import DizionePhonemizer

plain = DizionePhonemizer().identity("en-US")
taught = DizionePhonemizer(overrides={"kubernetes": "k ˌuː b ɚ n ˈɛ ɾ iː z"}).identity("en-US")
plain.revision.count(";")                       # 0
taught.revision.split(";")[1].split("==")[0]    # 'dizione-overrides'
plain.differs_from(taught)                      # ('revision',)

import shutil, tempfile
from scriptconv.phonemizers.dizione import DATA_DIR

mine = shutil.copytree(DATA_DIR, tempfile.mkdtemp() + "/data")   # a copy of the built directory
DizionePhonemizer(data_dir=mine).identity("en-US").revision
# 'scriptconv==<version>;dizione-data==64e830cee94a'
DizionePhonemizer(data_dir=mine, overrides={"kubernetes": "k ˌuː b ɚ n ˈɛ ɾ iː z"}).identity("en-US").revision
# 'scriptconv==<version>;dizione-data==64e830cee94a;dizione-overrides==2a98849635e5'
```

## What the revision covers

The same `revision` and the same constructor settings give the same symbols
for the same text. The `revision` lists the versions of the code and data that
give the phonemes. It does not hold most settings of the instance. A caller
that needs the same symbols later stores the settings with the `revision`.

| Setting | What it changes | In the revision |
| --- | --- | --- |
| `lowercase` | Whether the text is lowercased first | no |
| `in_word_chars` | The characters that stay between two letters | no |
| `replace_chars` | The text that replaces a character | no |
| `drop_chars` | The characters that the backend removes | no |
| `stress_notation` | How a stress mark is written: `acute`, `plus` or `none` | no |
| `form` of `UnicodeCodepointPhonemizer` | The Unicode normal form: `NFC` or `NFD` | no |
| `register` of `ArbtokPhonemizer` | The Arabic register: `pausal` or `full` | no |
| `data_dir` of `DizionePhonemizer` | The data that the engine reads | yes, as a hash |
| `overrides` of `DizionePhonemizer` | The pronunciation entries that win over the engine | yes, as a hash |
| `model` of `Orthography2IPAPhonemizer` | The word readings file of one language | yes, as `;o2i-readings==` and a hash of the entries, for that language |
| `keep_punctuation` of `TextFrontend` | Whether punctuation stays in the symbols | yes, as `;keep_punctuation` |

```python
from scriptconv.phonemizers import GraphemePhonemizer

plain = GraphemePhonemizer()
plain.identity("ru").revision                                   # 'scriptconv==<version>'
plain.phonemize_string("Ab-c (d); e", "en")                     # 'ab-c d, e'
GraphemePhonemizer(lowercase=False).phonemize_string("Ab-c (d); e", "en")    # 'Ab-c d, e'
GraphemePhonemizer(in_word_chars="").phonemize_string("Ab-c (d); e", "en")   # 'ab c d, e'
GraphemePhonemizer(drop_chars="").phonemize_string("Ab-c (d); e", "en")      # 'ab-c (d), e'
GraphemePhonemizer(replace_chars={}).phonemize_string("Ab-c (d); e", "en")   # 'ab-c d; e'
GraphemePhonemizer(stress_notation="plus").phonemize_string("приве\u0301т", "ru")   # 'прив+ет'
GraphemePhonemizer(stress_notation="plus").identity("ru").revision == plain.identity("ru").revision   # True

from scriptconv.phonemizers import UnicodeCodepointPhonemizer

[hex(ord(c)) for c in UnicodeCodepointPhonemizer(form="NFC").phonemize_string("é", "en")]   # ['0xe9']
[hex(ord(c)) for c in UnicodeCodepointPhonemizer(form="NFD").phonemize_string("é", "en")]   # ['0x65', '0x301']
```

A backend can hold other settings outside the `revision`. A caller stores
every constructor argument that it sets, with the `revision`.

The four settings marked "yes" add their own part to the `revision`, so they
need no separate record. The `espeak` backend puts the version of the espeak-ng binary
in the `revision`. An engine that is not a Python distribution and reports no
version to the backend is outside the `revision`.

## What changes it

A release of any listed distribution changes the `revision`, and
`differs_from` reports it first. A release of scriptconv changes it too, also
when the phonemes of the backend stay the same. A constructor argument or a
setting on the instance, such as a character rule, does not change it, except
the data directory and the overrides of `dizione` and the word readings file
of `orthography2ipa`, which add a part to the string. A backend class
that subclasses `BasePhonemizer` directly, outside scriptconv and its sister
packages, reports `scriptconv==X`.

A `TextFrontend` adds the stage libraries that it runs to the `revision`, and
sets `frontend` to `FRONTEND_VERSION`. The identity of a frontend is described
in [frontend.md](frontend.md#the-module-function), and the end of that page lists the cases
in which the `revision` is `None`.

## Compare two identities

`differs_from(other)` returns the names of the fields that changed, with
`revision` first. When both sides hold the same `revision`, a `version`
difference is not reported, because the spec that gives the phonemes did not
change.

```python
import dataclasses
from scriptconv.phonemizers import PhonemizerIdentity

stored = PhonemizerIdentity("espeak", "scriptconv-copyleft", "1.52", "pt", "scriptconv==1;x==1")
stored.differs_from(dataclasses.replace(stored, version="1.51"))                      # ()
stored.differs_from(dataclasses.replace(stored, revision="scriptconv==1;x==2", lang="pt-PT"))   # ('revision', 'lang')
stored.differs_from(dataclasses.replace(stored, revision=None, version="1.51"))       # ('revision', 'version')
```

A `revision` of `None` means that scriptconv cannot vouch for the stages, so
the `version` difference shows.

---
[← Prev](diacritics.md) · [Home](index.md) · [Next →](frontend.md)
