# From spelling to sound, `scriptconv.phonemizers`

<!-- agent-hint
covers: how to pick and call a phonemizer backend, the BasePhonemizer contract, the registry and the language defaults, punctuation, the graph edge and the sister packages
source: scriptconv/phonemizers/base.py, errors.py, engines.py, marks.py, phrases.py, registry.py, enums.py
generated: no
verify: python scripts/check_doc_page.py docs/phonemizers.md
see: docs/backends.md, docs/identity.md, docs/diacritics.md, docs/frontend.md
-->

This page tells how to pick a phonemizer backend and call it. The
backends themselves are in [backends.md](backends.md) and in the five family
pages that it links.

The other modules of scriptconv rewrite *symbols*. Phonemization tells how
text is *pronounced*, and that needs language knowledge: pronunciation
dictionaries, rule engines and neural models. The core holds no
grapheme-to-phoneme (G2P) rules. This subpackage wraps G2P **engines** behind
optional extras, gives each language a default backend, and lets the caller
choose another one.

## Example

```python
from scriptconv.phonemizers import phonemize, Phonemizer

phonemize("kaixo mundua", "eu")                      # 'kai̯ˈʃo munˈdua'
phonemize("hello", "en", override=Phonemizer.GRUUT)  # 'hɛlˈoʊ'
```

## Steps

1. Ask the registry for the default backend of a language. The result is a
   backend object, and the first call loads its engine.

```python
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer, phonemizer_for_lang

backend = phonemizer_for_lang("pt")
type(backend).__name__                                   # 'TugaphonePhonemizer'
```

2. Read text with `phonemize_string` for one string, or with `phonemize` for one
   phoneme list per sentence.

```python
backend.phonemize_string("Olá mundo. Tenho sede.", "pt") # 'ɔˈla ˈmũdu ˈteɲu ˈsedɨ'
backend.phonemize("Olá mundo. Tenho sede.", "pt")        # [['ɔ', 'ˈ', 'l', 'a', ' ', 'ˈ', 'm', 'ũ', 'd', 'u'], ['ˈ', 't', 'e', 'ɲ', 'u', ' ', 'ˈ', 's', 'e', 'd', 'ɨ']]
```

3. To choose the backend yourself, give `get_phonemizer` a `Phonemizer` member.
   The member names the backend, and its string value is the name in a voice
   configuration.

```python
graphemes = get_phonemizer(Phonemizer.GRAPHEMES)
graphemes.phonemize("Olá mundo. Tenho sede.", "pt")      # [['o', 'l', 'á', ' ', 'm', 'u', 'n', 'd', 'o'], ['t', 'e', 'n', 'h', 'o', ' ', 's', 'e', 'd', 'e']]
```

4. Find the backend in the reference page of its family. Each page lists the
   backends of the family with their class, extra and package, then the notes
   on each.

| Page | Backends |
| --- | --- |
| [backends-multilingual.md](backends-multilingual.md) | Characters, the engine wrappers and orthography2ipa |
| [backends-english.md](backends-english.md) | English and Liberian English |
| [backends-europe.md](backends-europe.md) | Portuguese, Basque, Galician, Mirandese, Russian and Lithuanian |
| [backends-east-asia.md](backends-east-asia.md) | Chinese, Japanese, Korean, Thai and Vietnamese, and F5-TTS |
| [backends-middle-east-africa.md](backends-middle-east-africa.md) | Arabic, Hebrew, Persian, Levantine and African languages |

The other pages of this part: [identity.md](identity.md) tells what a backend
reports about itself, [diacritics.md](diacritics.md) tells how marks are added
before G2P, [offline.md](offline.md) tells which backends download a model, and
[sentence-gate.md](sentence-gate.md) tells how to measure a frontend stage.

## The contract

Each backend subclasses `BasePhonemizer` and has the same methods:

| Name | Gives |
| --- | --- |
| `phonemize_string(text, lang) -> str` | The phoneme string of the whole text |
| `phonemize(text, lang) -> list[list[str]]` | One phoneme list for each sentence |
| `phonemize_lazy(text, lang)` | The same lists, one at a time, so a consumer can start on the first sentence before the next one is read |
| `phonemize_to_list(text, lang) -> list[str]` | The sentences of `phonemize_lazy` joined in one list |
| `alphabet=` | The output symbol set, for an engine that can write more than one (`Alphabet.IPA`, `Alphabet.ARPA` or a notation of the engine) |

**Normalisation is a hook.** A speech pipeline writes numbers, dates and
abbreviations as words before G2P, so that "call me at 5" does not reach the
backend as a digit. That needs language resources that scriptconv does not
ship. Pass `normalizer=`, a `(text, lang) -> str` callable, and
`phonemize_lazy` runs it first. Without it, the backend reads the text as
written. So a pipeline with a normaliser and one without it give different
phonemes for text with digits. `TextFrontend` takes the same callable as its
`normalizer` hook and runs it in a fixed stage order, see
[frontend.md](frontend.md).

**A backend can own a stage.** The class attribute `owned_stages` names the
stages that a backend always runs itself, so a frontend skips them. The names
are `normalize` and `diacritize`. Tugaphone owns `normalize` and `diacritize`,
euskaphone owns `normalize`, and Arbtok owns `diacritize`. A
stage that a backend runs only with an optional dependency is not owned.

**A backend can read the clause mark.** The class attribute
`clause_mark_langs` names the languages in which a rule of the backend reads
the mark that ends a clause, such as a question that changes the stress. In
such a language, the backend gets each chunk without punctuation, then the
mark that ends it: `Cumo te chamas?` reaches the backend as `Cumo te chamas?`,
with `keep_punctuation` on or off. An ellipsis is no such mark. Any other
backend gets the chunk without punctuation. `reads_clause_mark(lang)` gives
the answer. The Mirandese backend and orthography2ipa declare `mwl`,
`mwl-x-sendim` and `mwl-x-ifanes`.

**A backend declares its languages and alphabets.** The class attribute
`SUPPORTED_LANGS` lists the language tags that the backend reads. `get_lang`
matches a tag against the list, and raises `UnsupportedLanguageError` when no
tag is close. A backend with no list takes any language. A backend with a
different rule overrides `get_lang`. The class attribute `SUPPORTED_ALPHABETS`
lists the alphabets that the backend emits, and the constructor refuses any
other. `require_engine(module, label, extra)` in `scriptconv.phonemizers.engines`
imports an optional engine, and its `ImportError` names the extra to install.

**A backend reports what produced its output.** `identity(lang)` returns the
backend, the engine, its installed version, the resolved language and a
`revision` string. See [identity.md](identity.md).


**Failures have types.** Each error below is a `FrontendError`, which is a
`ValueError`. `UnsupportedLanguageError` means the backend has no reading for
the language. `StageError` means a stage failed. `UnreadTextError` means text
stayed unread, and its `unread` attribute lists that text.
`ModelUnavailableError` means a model cannot load.

**Punctuation is opt-in.** By default no punctuation reaches the phonemes, and
the voices trained on that output learned none. Each sentence is then one list
of `phonemize(text)`: a `:`, `;`, `...` or `|` inside a sentence is a space, as
a `,` is. In Greek a `;` is the question mark, so it ends the sentence. The
tags `el`, `ell` and `gre` name Greek.

When punctuation is removed, a single hyphen between letters stays in the
word, as `flew-slowly` does. The Armenian hyphen (U+058A) and the Hebrew maqaf
(U+05BE) become that hyphen. A dash immediately between a letter and a letter
or digit gives a space, as `flew—slowly` gives `flew slowly`. Two or more
hyphens or dashes immediately between two letters or digits also give one
space. A dash run followed by punctuation or a combining mark does not give
that space.

When punctuation is removed, a run of `/ ( ) [ ] …`, double quotes and `.`
between two letters with no space gives one space: `either/or` gives
`either or`, and `said("yes")and` gives `said yes and`. A single `.` gives a
space only from a lower-case to an upper-case letter: `end.Start` gives
`end Start`, and `e.g` gives `eg`. Between two digits the mark stays. At the
start or the end of the text it is removed with no space.

A `,`, `;`, `،` or `؛` between two letters ends a clause: `yes,no` gives the
same phonemes as `yes, no`, through `phonemize`, `phonemize_to_list` and
`TextFrontend`, with punctuation kept or removed. In Greek the `;` is the
question mark and ends a sentence, and `phonemize_to_list` puts a space
between the two sentences, as it does for `τι; όχι`. A letter can carry
combining marks, and a zero-width joiner or non-joiner (U+200C, U+200D) before
the mark belongs to the word, as in the Malayalam `അവന്‍,അവള്‍` or the Persian
`می‌,نه`. A `:` between two letters stays in the word, as in the Finnish
`EU:n`, and any mark between two digits stays, as in `3,5`. A single
letter before the mark is a word of its own, so `N,N-dimethyl` reads `N` and
`N-dimethyl` apart.

Set `keep_punctuation = True` on the instance, or pass `keep_punctuation=True`
to `get_phonemizer`, to keep it as Piper does. Each clause is then phonemized
alone and followed by its symbol: `.` `?` `!` alone, and `,` `:` `;` followed
by a space. The Arabic `،` `؛` `؟` map to the same symbols.

A dash with a space on both sides ends a clause too, and its symbol is `;`, as
in espeak-ng: `Paul — mon frère — arrive.` reads `Paul; mon frère; arrive.` A
`‒`, `–`, `—` or `―` is such a dash, and a hyphen is not. A mark beside the
dash wins, so `Oui, — dit-il.` reads `Oui, dit-il.` A dash between two numbers
of a range gives no symbol, with a currency sign or the same unit too:
`1990 – 1995`, `$5 – $10`, `10 € – 15 €`, `9 h – 18 h`. A dash at the start of
a line starts a list item.

A speaker can also pause at other marks. Set `pause_at_all_marks = True`, or
pass it to `get_phonemizer` or to `FrontendConfig`, to give them a symbol. It is
off by default, because a voice reads best the symbols of its training text. It
changes nothing without `keep_punctuation`.

| In the text, with `pause_at_all_marks` | Symbol |
| --- | --- |
| An em dash that is glued to a word, a hyphen with a space on both sides, `--`, a list bullet | `;` |
| `…` inside a sentence, and `...` that is glued to the next word | `;` |
| `...` before a space: the sentence split ends a sentence there | `.` |
| `…` or `...` at the end of a sentence, with no `,` `:` `;` beside it | `.` |
| A round or square bracket at the edge of a word | `,` |

So `C'est… compliqué.` is one sentence with a `;`, and `C'est... compliqué.` is
two sentences. Marks with no word between them give one symbol: a `?` or `!`
first, then a written `,` `:` `;`, then the table. So
`Paul (mon frère), arrive… ?` reads `Paul, mon frère, arrive?`, and the last
mark of `(Rien.)` is its `.`. A symbol that the backend reads stays between its
marks: `Press (+) now` reads `Press, +, now`.

These marks give no symbol: a hyphen or an en dash between two letters
(`porte-monnaie`, `Lisboa–Porto`), a bracket inside a word (`ami(e)s`), a dash
between two numbers as above, an ellipsis that is glued to two numbers
(`10...20`), the hyphens of a command option (`pip install --upgrade`) and the
dots of a path (`cd ../docs`). With a space, `10… 20` gives `;`.

A break changes the words beside it, because the backend reads each side alone.
espeak-ng reads the strong form of "and" in `see [1] and [2]`, and it makes no
French liaison over the break.

A line break alone gives a space, because a file can wrap a sentence over two
lines. A space, a no-break space (U+00A0) or a narrow no-break space (U+202F)
before a mark changes nothing, so French spacing reads as any other.
`split_phrases(sentence, all_marks=False)` in `scriptconv.phonemizers.phrases`
gives the pairs of phrase and symbol.

The class attribute `marks_phrases = False` keeps the clause marks only, for a
backend whose output is the text (`graphemes`, `unicode`). A backend that owns
`normalize` does the same, because its rules read the marks.

With `keep_punctuation` set, `phonemize_to_list(text)` equals the sentences of
`phonemize(text)` joined, so a voice trains on the same sequence that it reads
later. A backend that overrides `phonemize_to_list` or `phonemize_lazy` keeps
its own output and ignores the flag. In either mode `phonemize_to_list` never returns the line
break that espeak-ng prints at a clause break.

## The registry and per-language defaults

Each backend is a `Phonemizer` enum member. Its string value is wire format:
configuration files store these strings, so they do not change. The registry
maps each member to its module, its class and its extra. A class imports only
when it is used, and a missing package raises an `ImportError` that names the
extra to install. So each member either resolves or tells why it cannot.

`phonemizer_for_lang(lang, alphabet=Alphabet.IPA, override=None, model=None)`
picks the backend for a language. `override=` always wins. Then it takes the
first of these that can write the requested alphabet:

1. The candidates of `LANG_DEFAULTS` for the primary subtag, in order:

   | Language | Candidates |
   | --- | --- |
   | `ar` | arbtok |
   | `eu` | euskaphone |
   | `mwl` | Mirandese, from its orthography2ipa specs |
   | `pt` | tugaphone |
   | `he` | phonikud |
   | `lir` | kolokwa |
   | `gl` | Cotovía, then orthography2ipa, then espeak |
   | `ru` | vosk, then orthography2ipa, then espeak |

   Cotovía writes only its own notation, and vosk only the vosk-tts
   inventory. So Galician and Russian take them only when the caller asks for
   that alphabet, and IPA goes to orthography2ipa.
2. orthography2ipa, for IPA, when it has a spec for the language.
3. espeak, the last resort: the espeak-ng program, or the pure-Python espyak
   port when the program is not installed.

**Arabic never falls back.** When no Arabic candidate can write the alphabet,
`phonemizer_for_lang` raises `ValueError`, and a missing arbtok raises
`ImportError`. Wrong phonemes are worse than no phonemes.

## Joining the graph

Phonemization enters the [conversion graph](graph.md) only when the caller
adds it:

```python
from scriptconv import DEFAULT_GRAPH
from scriptconv import phonemizers

g = DEFAULT_GRAPH.extend(phonemizers.register)
g.convert("bom dia", "text", "ipa", lang="pt")   # 'ˈbõ ˈdiɐ'
g.convert("hello", "text", "arpa", lang="en", override=Phonemizer.GRUUT)  # 'HH EH L OW'
```

`register` adds the `text` node, the ordinary written form of the language
that the `lang=` context key names. It adds two edges, `text -> ipa` and
`text-diacritized -> ipa`. Each one phonemizes with the default backend of the
language, or with the `override=` backend, and takes the model from the
`phonemizer_model=` context key. The second example routes on from `ipa` to
`arpa` through the notation edges. `DEFAULT_GRAPH` itself holds no edge that
gives sound.

## Backends in scriptconv-copyleft and scriptconv-nonfree

A wrapper is not in scriptconv when its own code or a dependency of its
engine is under a copyleft or a non-commercial licence. A wrapper that only
starts a separate program stays: Shami starts the espeak-ng command.
Two sister packages hold those wrappers, and their vendored code, under the
licences of that code:

- **scriptconv-copyleft** holds KoG2P and the espeak, Cotovía, AhoTTS,
  transphone, misaki, g2pfa, g2pk and pykakasi wrappers, the Lithuanian
  pitch-accent backend `espeak_lt_accent`, the Hebrew `hebrew_ipa`, Japanese
  `openjtalk_prosody` and Thai `tltk` backends, the Nepali and English `pawp`
  backend, the Russian and English `tiny_vanya` backend, and the Japanese functions of `scriptconv.readings`.
- **scriptconv-nonfree** holds mantoq, iqra_phonetiser and their wrappers
  (Mantoq, Halabi, Iqra), and the viphoneme, africa-g2p and ghana-g2p
  wrappers.

The registry keeps every member and its extra. Such a member imports from
its sister package when it is resolved, and its extra installs that package,
so `pip install scriptconv[espeak]` gives the espeak backend. Without the
sister package, `get_phonemizer` raises an `ImportError` that names the
extra. scriptconv never imports a sister package when scriptconv itself
imports.

Import these classes from the sister package, for example
`from scriptconv_copyleft.phonemizers.mul import EspeakPhonemizer`, or
construct them through `get_phonemizer`.

---
[← Prev](graph.md) · [Home](index.md) · [Next →](diacritics.md)
