# Add marks before G2P, `diacritize`

<!-- agent-hint
covers: the diacritize stage: which languages have a diacritizer, what each one adds, how a frontend and a backend hook into the stage, and how stress marks are read or removed
source: scriptconv/diacritics.py, scriptconv/frontend.py (_diacritize, _hooks), scriptconv/phonemizers/base.py (owned_stages, accepted_hooks, replace_stress_mark)
generated: no
verify: python scripts/check_doc_page.py docs/diacritics.md
see: docs/offline.md, docs/frontend.md, docs/graph.md
-->

Some spellings leave out information that a G2P engine needs: the vowels of
Arabic and Hebrew, the stress of Russian, the open or closed vowel of a
Portuguese homograph. The function `scriptconv.diacritics.diacritize` adds
those marks before the backend reads the text. This page tells which
languages have a diacritizer, what each one adds, and how the stage connects
to a frontend and a backend.

## Example

```python
from scriptconv.diacritics import diacritize, strip_diacritics

diacritize("Tenho muita sede hoje.", "pt")   # 'Tenho muita sêde hoje.'
diacritize("замок стоит на горе", "ru")       # 'за́мок сто́ит на горе́'
diacritize("مرحبا بكم", "ar")                  # 'مَرْحَبًا بِكَمْ'
diacritize("hello", "en")                     # 'hello'
strip_diacritics("за́мок", "ru")               # 'замок'
```

A language with no diacritizer comes back unchanged, as `en` does. The marks
come from models, so the first call of a language can download one. See
[offline.md](offline.md).

## Routing by language

Some spellings leave out information that a G2P engine needs. The function
`scriptconv.diacritics.diacritize(text, lang="und", diacritizer_model=None, waqf=None)`
adds those marks before the backend reads the text. A phonemizer runs no
diacritizer itself: `TextFrontend` runs `diacritize` in its diacritize stage,
and the graph runs it on its `text -> text-diacritized` edge.

`diacritize` sends the text to one of four backends by the language. Each
backend loads only when it is used, and a missing one raises an `ImportError`
that names its extra. `phonikud_model=` and `model=` are other names of
`diacritizer_model`. Text in any other language comes back unchanged.

| Language | Backend | Extra | What it adds |
|---|---|---|---|
| `he` | phonikud, or Nakdimon with `diacritizer_model="nakdimon"` | `he` | niqqud, without the `\|` that phonikud writes after a prefix letter |
| Arabic in Arabic script, as linguatag reads the tag: `ar` with any region, the individual Arabic languages such as `arz`, `apc` and `ary`, and Hassaniyya `mey`. Not `ar-Latn`, and not `acy` and `pga`, which CLDR writes in Latin script | text2tashkeel; `waqf=True` gives the pausal form | `tashkeel` | tashkeel, hamza and dagger alef |
| The 24 primary subtags of `STRESS_LANGS`: `ru`, `uk`, `be`, `bg`, `mk`, `sl`, `lv`, `hy`, `ka`, `az`, `ba`, `cv`, `kbd`, `kjh`, `kk`, `ky`, `mdf`, `myv`, `sah`, `tg`, `tt`, `udm`, `uz` and `xal` | stressonnx | `stress` | word stress |
| Tags at linguatag distance 0 from `pt-PT`: `pt`, `pt-PT`, `pt-Latn-PT`, `por`, and lects such as `pt-PT-x-porto`. Not `pt-BR`, `pt-AO` or `pt-MZ` | bifonia, which receives the tag with `pt` as its primary subtag | `pt` | sense marks on heterophonic homographs |

phonikud is the Hebrew default.
`diacritize(text, "he", diacritizer_model="nakdimon")` uses Nakdimon instead (Gershuni and Pinter,
"Restoring Hebrew Diacritics Without a Dictionary", Findings of NAACL 2022).
Nakdimon predicts a vowel point, a dagesh and a shin or sin dot for each
letter. Text that already holds a vowel point, a dagesh or a shin or sin dot
stays as written. The code comes from Nakdimon. The code and the model are
under the MIT licence:

| File | Source | Revision | Size | Licence |
|---|---|---|---|---|
| `Nakdimon.onnx` | github.com/elazarg/nakdimon, `nakdimon/data/` | `5b73cdd6a43ad465faabc8c1118933592df356c8` | 21 MB | MIT |

Stress is free in all of the stress languages, and their spelling writes it
seldom or never. In East Slavic, stress also moves between the forms of a
word, and an unstressed vowel reduces: Russian о is [ɐ] or [ə] by its distance
from the stress. So a wrong or missing mark changes the vowels of the whole
word, not only its stress. The other families need the mark for the place of
the stress. stressonnx writes a combining acute (U+0301) after the stressed
vowel, or after a stressed syllabic р in Macedonian (`цр́ква`). stressonnx serves 26 tags, because `az` and `uz` each have a Cyrillic
and a Latin model. The full tag, such as `az-Latn`, goes to stressonnx
unchanged, so it picks the right model. A bare `az` or `uz` names no model,
and its text comes back unchanged.

European Portuguese has heterophonic homographs: the meaning gives the
pronunciation (*sede* "thirst" is closed *sêde*, and *sede* "seat" is open
*séde*). bifonia writes an open or a closed vowel mark on these words. The
marks are ordinary Portuguese spelling, so any G2P engine reads them: a rule
engine, a neural model or espeak. Brazilian Portuguese has another vowel
system, so `diacritize` gives `pt-BR` text back unchanged.

Hebrew and stress routing compare the primary subtag exactly, so Berber
(`ber`) never matches Belarusian (`be`). Arabic and European Portuguese
routing ask linguatag, so Aragonese (`arg`) and Mapudungun (`arn`) never reach
tashkeel.

`scriptconv.diacritics.register` adds the same step to a graph. It adds the
lang-contextual node `text-diacritized` and two edges:
`text -> text-diacritized` runs `diacritize`, and `text-diacritized -> text` runs
`strip_diacritics`. Neither edge is lossless. The first one runs a model, and
strip maps a marked letter and its bare letter to one string. A cheapest route
never visits a node twice, so a route takes the round trip only when the
caller asks for `text-diacritized`.

Strip removes only the marks that a backend adds: the combining acute and
grave for stress, tashkeel for Arabic and niqqud for Hebrew. It does not
remove every combining mark, so precomposed letters stay: Cyrillic й and ё,
Latvian macrons, Azerbaijani ç and ö, and the Arabic hamza carriers. Strip
works only for these added marks. For a language with no added marks, such as
English, it raises `ValueError` saying that scriptconv has no overlay
diacritics. European Portuguese raises the same exception for a different
reason: there the marks are spelling:

```python
from scriptconv import DEFAULT_GRAPH
from scriptconv import diacritics

g = DEFAULT_GRAPH.extend(diacritics.register)
g.convert("Tenho muita sede hoje.", "text", "text-diacritized", lang="pt")
# 'Tenho muita sêde hoje.'
g.convert("за́мок", "text-diacritized", "text", lang="ru")   # 'замок'
g.convert("sêde", "text-diacritized", "text", lang="pt")     # ValueError: cannot strip diacritics for lang='pt'
```

The graph edge calls `diacritize`. It is not a second implementation.

## Hooks: where the stage runs

`diacritize` is a stage of `TextFrontend`, the fifth one, which runs before the
backend reads a chunk. [frontend.md](frontend.md#the-order-of-the-stages) gives
the whole order. Three settings decide whether it runs.

`Stages(diacritize=True)` runs it, and `Stages(diacritize=False)` skips it. When
neither the call nor `FrontendConfig.stages` sets the value, Arabic in Arabic
script diacritizes and every other language does not. `diacritizer_model` names
the model of the diacritizer, as `diacritize` takes it.

```python
from scriptconv.frontend import FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers import Phonemizer

frontend = TextFrontend(FrontendConfig("pt-PT", Phonemizer.GRAPHEMES))
frontend.phonemize("Tenho sede.", Stages(diacritize=True))    # [['t', 'e', 'n', 'h', 'o', ' ', 's', 'ê', 'd', 'e']]
frontend.phonemize("Tenho sede.", Stages(diacritize=False))   # [['t', 'e', 'n', 'h', 'o', ' ', 's', 'e', 'd', 'e']]
```

A backend can own the stage. The class attribute `owned_stages` lists the
stages that a backend always runs itself, and the frontend then skips them. The
tugaphone backend owns `normalize` and `diacritize`, arbtok owns `diacritize`,
and tinyvoca_ru owns `diacritize`.

```python
from scriptconv.phonemizers.pt import TugaphonePhonemizer
from scriptconv.phonemizers.ar import ArbtokPhonemizer

sorted(TugaphonePhonemizer.owned_stages)   # ['diacritize', 'normalize']
sorted(ArbtokPhonemizer.owned_stages)      # ['diacritize']
```

A backend can accept the stage as a hook. The class attribute `accepted_hooks`
lists the stages that the backend takes as callables. The orthography2ipa
backend accepts `normalize` and `diacritize`, so the frontend gives it a
diacritize callable that keeps the letters of its input and adds only the
combining marks. The backend then runs the callable on the runs of text that it
reads.

```python
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer

sorted(Orthography2IPAPhonemizer.accepted_hooks)   # ['diacritize', 'normalize']
```

When the extra of a diacritizer is missing, a frontend with `strict=False`
logs a warning at each call and reads the text without marks. With
`strict=True`, a frontend whose configuration diacritizes raises `ImportError`
when it is built, and a call that turns the stage on raises `StageError`. The
message names the extra. [troubleshooting.md](troubleshooting.md) shows the
second case.

The graph has the same stage as two edges. `scriptconv.diacritics.register`
adds them, as the end of the routing section shows.

## Stress marks and the backends that read them

stressonnx writes the stress mark U+0301 after the stressed vowel, which can
be a syllabic р in Macedonian. A backend
reads the mark only in the languages that it declares in
`stress_mark_langs`, and `reads_stress_mark(lang)` gives the answer through
linguatag, so `ru-RU` matches `ru` and `uk` does not.

In a language that stressonnx marks and that the backend does not declare,
the backend removes U+0301 from its text before it reads it. Then the marked
text gives the same output as the plain text. The removal is in
`BasePhonemizer`, on every method that takes text, so a direct call and a
`TextFrontend` call give the same output. A text method must be an instance
method: a `staticmethod` or `classmethod` in its place raises `TypeError`
when the class is made.

linguatag matches the language to a stressonnx tag, the same way as the
declaration, so `rus` and `ukr` get the removal and `kk-Latn` does not. The
removal takes only a U+0301 after a vowel letter of the script that
stressonnx writes for the language: Cyrillic for `ru`, Latin for `lv` and
`sl`, Georgian for `ka`, Armenian for `hy`. In Macedonian it also takes the
mark after р, which is a vowel in `прст` and `црква`. Every other acute is spelling and
stays: in a language that stressonnx does not mark (`café` in `pt-PT`),
after a letter of another script (`café` in Russian text), and after any other
consonant (the NFD Macedonian letters ѓ and ќ). The removal also keeps the
combining grave (U+0300).

In a language that stressonnx writes in Latin script (`lv`, `sl`, `az-Latn`
and `uz-Latn`, and bare `az` and `uz`), an NFD acute on a Latin vowel looks
the same as a stress mark, so the removal also takes it: an NFD `café` in
such a text becomes `cafe`.

A declaration comes from a probe, not from a guess. The probe reads each word
of a word list plain and marked, with each backend that loads and each
language that the backend serves. A language is declared only when the mark
moves the stress onto the marked vowel and changes nothing else:

```bash
python scripts/probe_stress_marks.py words.tsv --out cells.tsv
```

`words.tsv` has the columns `lang` and `marked`, one marked word per row.

| Backend | Reads U+0301 in |
| --- | --- |
| `vosk` | `ru` |
| `graphemes` | every language, as text: `stress_notation="acute"` keeps U+0301, `"plus"` writes `+` before the stressed vowel (`прив+ет`), `"none"` removes it |
| `unicode` | every language, as a codepoint |
| `f5tts_char`, `f5tts_pinyin` | every language, as a character of the text |
| every other backend in scriptconv | none |

A backend in scriptconv-copyleft or scriptconv-nonfree declares its own
languages in the same attribute.

The goruut backend removes these marks too, and no key of goruut maps them. See [goruut and stress marks](backends-multilingual.md#goruut-and-stress-marks).

---
[← Prev](phonemizers.md) · [Home](index.md) · [Next →](spellings.md)
