# Backends for English

<!-- agent-hint
covers: the English backends and Liberian English: what each gives, its data, its limits and its model files
source: scriptconv/phonemizers/en.py, dizione.py, leokani.py, nemo_ipa.py, lir.py
generated: yes for the table between the family markers, by scripts/backend_table.py. Edit the registry or the family map and run the script, not the output
verify: python scripts/backend_table.py --check && python scripts/check_doc_page.py docs/backends-english.md
see: docs/backends.md, docs/offline.md, docs/identity.md
-->

This page tells what each English backend gives, which data it needs and where it stops. Three of them read American English only.

```python
from scriptconv.phonemizers import Phonemizer, phonemize

phonemize("It costs $12.", "en-US", override=Phonemizer.DIZIONE)   # 'ɪt kˈɔsts twˈɛlv dˈɑːlɚz'
```

## Backends

The table lists each backend of this family. [backends.md](backends.md) lists all of them.

<!-- family:start -->
| Backend | Class | Extra | Package | Since | Language default |
|---|---|---|---|---|---|
| `misaki_en` | `MisakiEnPhonemizer` | `misaki` | scriptconv-copyleft | 0.0.3a12 |  |
| `deepphonemizer` | `DeepPhonemizer` | `en-phonemizers` | scriptconv | 0.0.3a12 |  |
| `openphonemizer` | `OpenPhonemizer` | `en-phonemizers` | scriptconv | 0.0.3a12 |  |
| `g2pen` | `G2PEnPhonemizer` | `en-phonemizers` | scriptconv | 0.0.3a12 |  |
| `dizione` | `DizionePhonemizer` | `en-phonemizers` | scriptconv | 0.0.4a99 |  |
| `leokani` | `LeokaniPhonemizer` | `en-phonemizers` | scriptconv | 0.0.4a136 |  |
| `nemo_ipa` | `NemoIpaPhonemizer` | `en-phonemizers` | scriptconv | 0.0.4a151 |  |
| `kolokwa` | `KolokwaPhonemizer` | `lir` | scriptconv | 0.0.4a137 | `lir` |
<!-- family:end -->

## Kolokwa, Liberian English

`Phonemizer.KOLOKWA` reads Liberian English (Kolokwa, ISO 639-3 `lir`) with
the kolokwa-g2p model of michsethowusu, a Forward Transformer of the
`phonemize` package, with a pronouncing dictionary of 12,006 words. It runs an
ONNX export of the model on onnxruntime, with no torch. It is the default for
`lir`. It does not read `en` or `en-LR`, so the default for those tags does
not change. Install it with `pip install scriptconv[lir]`.

```python
from scriptconv.phonemizers import phonemizer_for_lang

phonemizer_for_lang("lir").phonemize_string("da man dey go drink cold water", "lir")
# 'ðæ mæ̃n de ko tɹɪ̃ŋk ko wɔtə˞'
```

The text reads as `phonemize` 0.2.4 reads it, and the output is the same.
Each character that is not a letter, a digit, a space, a hyphen or one of
`().,:?!/–` goes, so an apostrophe goes. A digit stays in the text, but the
model has no symbol for it, so it gives no phonemes. The text splits at
spaces and at those marks, which stay in the output. A word that is not in the
dictionary splits at hyphens and before each inner capital, so `DIY` gives
`d-a-j`. The model reads at most 5,000 ids. With two bounding ids and three ids
per letter, a spelling of more than 1,666 letters raises `ValueError`.

The model files must have their pinned sha256. With no network and no cached
copy that passes the check, the constructor raises `ModelUnavailableError`.

| File | Source | Revision | Size | Licence |
|---|---|---|---|---|
| `model.onnx`, `kolokwa.json` | Hugging Face model `TigreGotico/kolokwa-g2p-onnx`, the ONNX export of `michsethowusu/kolokwa-g2p` at `92ed3b721a4f80f98d5b741fdd16352ca320f121` | `3729a707e532ba2929c884288bacf5d5d76f7316` | 59 MB | MIT |

## dizione, American English

`Phonemizer.DIZIONE` reads American English text into IPA. The engine is
[dizione](https://github.com/n4ze3m/dizione), Apache-2.0. Its code is vendored
byte for byte under `scriptconv/phonemizers/_thirdparty/dizione/`, with its
licence and the upstream commit in `UPSTREAM.md`. dizione looks words up in a
dictionary built from CMUdict. It picks the reading of a homograph from the
words around it, and a small model guesses the words that the dictionary does
not have. Its own text rules read numbers, dates, money, units and
abbreviations. Install the backend with `pip install scriptconv[en-phonemizers]`,
which holds numpy for that model.

```python
from scriptconv.phonemizers.dizione import DizionePhonemizer

dz = DizionePhonemizer()
dz.phonemize_string("You read it yesterday.", "en-US")  # 'juː ɹˈɛd ɪt jˈɛstɚdˌeɪ'
dz.phonemize_string("It costs $12.", "en-US")  # 'ɪt kˈɔsts twˈɛlv dˈɑːlɚz'
```

The built data (the dictionary, the alignment table, the model and the
homograph weights, 5.4 MB) ships in the wheel, in `_thirdparty/dizione/built/`,
the folder where dizione itself looks for it. The files are byte-identical
copies of the folder `phonemizer/` of `n4ze3m/tiny-voca` at revision
`e5f9b116`, and `DATA_DIR` names the folder. The backend needs no download and
works offline. Pass `data_dir=` to read another build from a directory. The
backend never reads the `DIZIONE_DATA` environment variable. The dictionary,
alignment table and model come from CMUdict (`LicenseRef-CMUdict`, in
`built/LICENSE.cmudict`). The homograph weights come from the Wikipedia
Homograph Data (Apache-2.0, in `built/LICENSE.homograph-data`), and most of
their pronunciations come from CMUdict.

dizione reads the text itself, so the backend owns the `normalize` stage,
and the frontend runs no normaliser before it. The backend reads whole text
(`reads_whole_text`): `TextFrontend` gives it the whole text, and dizione cuts
its own output at its own marks. `phonemize_segments(text, lang)` gives one
segment per clause, with the mark that ends it and a `stress` stream in step
with its characters. A clause ends after a run of `, . ? ! ; :` that follows a
sound, and it ends a sentence when the run holds `.`, `?` or `!`. A full stop
that dizione reads as part of an abbreviation, as in `Mrs.`, ends nothing. A
closing bracket after the run, or a quotation mark that closes an open
quotation, stays with the clause that ends, and so does a clause mark after
it, as in `"Stop." .`, so no clause starts with a mark. A `!` or `?` between
two letters with no space after it, as in `Sim!Não!`, is no clause mark: the
backend reads it as a space, in `tokens()` too. A sentence that a blank line
follows ends a paragraph, unless dizione's own rules read the blank line away,
as in `Jan.\n\n5`. dizione reads a blank line as a space, so a blank line
after `:`, `;`, an ellipsis or a title ends no paragraph. With
`keep_punctuation`, the frontend writes the clause symbol of each mark.

`DizionePhonemizer(tokens=True)` changes `phonemize_segments` only: each
segment is then a clause of dizione's own tokens, with its own `<bos>` and
`<eos>`, its marks, and `ids` and `stress` streams. `TextFrontend.segments`
groups them into chunks of any size and removes the inner `<eos>` `<bos>`
pairs, so its sentence chunks equal `token_segments(text)`, and its `NONE`
chunk equals `tokens(text)`. An inline block goes inside the chunk's `<bos>`
and `<eos>`, with dizione's `<sp>` as its word break, as dizione reads a word
in the place of the block. `mark_symbols(marks)` gives the tokens that dizione
writes for a run of marks after a word, with their ids and stress: `…` for
`...`, `"` for `»`, and a repeated mark once. They are the tokens after the
word in dizione's own read of a word and the marks, because dizione reads
some runs alone as an emoticon: `;*` alone gives no token, and after a word it
gives `;`. The frontend writes them after a block, so `Wait [[ab]].` ends in
`a b . <eos>`, as `Wait cat.` ends in `k æ t . <eos>`. Without `tokens=True`
it returns `None`.

The IPA string has a space between two words and a stress mark directly
before its vowel, as dizione writes it. It has no control symbol (`<bos>`,
`<eos>`, `<pad>`, `<sp>`) and no punctuation, because `.` is the IPA syllable
break. A TTS engine that reads dizione's token ids needs more than the IPA
string, so `DizionePhonemizer.tokens(text)` returns dizione's own
`Phonemized` object unchanged: the symbols, the ids into
`dizione.symbols.SYMBOLS` and the stress of each symbol (0, 1 or 2).
`token_segments(text)` gives the same sequence cut into sentences, each with
its own `<bos>` and `<eos>`. Joined, with each inner `<eos>` `<bos>` pair and
its ids and stress removed, the sentences are `tokens(text)`.
dizione's code and data ship in scriptconv, so the `revision` of
`identity(lang)` is `scriptconv==X`. The `revision` never hashes code. It
hashes user data in two cases, and each adds a part, in this order:

- `data_dir=` names a directory other than the shipped one: `;dizione-data==`
  and the first 12 hexadecimal digits of the sha256 over the name, the length
  and the bytes of each top-level file in that directory, in sorted name order.
  A changed licence or `sources.json` changes it too. A copy of the same files at
  any path gives the same value. The backend computes it once for each
  instance.
- Overrides take effect, from `overrides=` or from `DIZIONE_OVERRIDES`:
  `;dizione-overrides==` and the first 12 hexadecimal digits of the sha256 of
  the override entries. The same entries give the same value from a mapping or
  from a file at any path.

With both, the `revision` is
`scriptconv==X;dizione-data==<12 hex>;dizione-overrides==<12 hex>`.

`overrides=` takes pronunciations that win over every other source, in
CMUdict notation or as phones with stress marks:
`DizionePhonemizer(overrides={"kubernetes": "k ˌuː b ɚ n ˈɛ ɾ iː z"})`. A
phone outside dizione's inventory raises `ValueError`.

Limits:

- The token sequence holds no spaces, so a closing quote and an opening quote
  look the same. The backend reads each `"` in the text: a `"` after a space
  opens a quotation, and any other closes one. For `'` it counts the marks,
  so a `'` that dizione keeps for an elision, as in `rock 'n' roll`, moves
  that count.
- dizione ends a sentence after each initial of a name:
  `J. R. R. Tolkien wrote it.` reads as four sentences. The words are right, but at `SENTENCE`
  size a voice speaks each initial as its own utterance, with a final fall.
  Use `PARAGRAPH` or `NONE` size for such text.
- dizione reads American English only. A tag must resolve to `en-US`, or to
  a lect of it such as `en-US-x-nyc`. A bare `en` is British English by the
  default-region rule, so it is refused with `UnsupportedLanguageError`, like
  `en-GB` and every other region.
- dizione also reads the overrides file named by the environment variable
  `DIZIONE_OVERRIDES`, in every instance. Unset it to get only the overrides
  that you pass.
- About one unknown word in three that the model guesses has an error, and
  foreign names have the most.
- A spelling longer than the longest word of the dictionary, 28 letters, is
  read in pieces. The backend cuts it into pieces of at most 28 characters,
  reads each piece as it reads a word, and joins the pieces with no space
  between them, as it joins the parts of a hyphenated word. Each piece keeps
  its own main stress. A hyphen, a mark and a part of a web address are
  separate words to dizione already, so they keep their reading, and so does
  every word of 28 letters or fewer. Without the bound, the unknown-word model
  reads the whole run and the aligner matches its letters to its phones with a
  table of one cell per letter and per phone, so a run of that length with no
  end exhausts the memory of the machine.
- `keep_punctuation` has no effect: the IPA string has no punctuation, and
  `tokens()` has all of it.

## Leokani G2P, American English

`Phonemizer.LEOKANI` reads American English text into the phoneme codes of
Kokoro and misaki. The engine is
[Leokani G2P](https://github.com/Milliwatt-Labs/leokani-g2p) by Milliwatt
Labs. Its code is MIT, and its model files are CC BY 4.0. The code is
vendored byte for byte under `scriptconv/phonemizers/_thirdparty/leokani/`,
with its `LICENSE`, its `NOTICE` and its source revision. Leokani G2P looks
each word up in its lexicon and guesses the other words with a
letter-to-sound model. A context model then picks how each word is said in
its clause. Install the backend with `pip install scriptconv[en-phonemizers]`,
which holds numpy, onnxruntime and huggingface_hub.

```python
from scriptconv.phonemizers import Phonemizer, get_phonemizer

leokani = get_phonemizer(Phonemizer.LEOKANI)
leokani.phonemize_string("The wind was cold, so we read inside.", "en-US")
# 'ðə wˈɪnd wʌz kˈOld, sˌO wi ɹˈid ɪnsˈId.'
leokani.phonemize("The wind was cold, so we read inside.", "en-US")[0][:8]
# ['ð', 'ə', ' ', 'w', 'ˈ', 'ɪ', 'n', 'd']
```

The output alphabet is `Alphabet.IPA`, with the codes that the `misaki_en`
backend writes: `A`, `I`, `O`, `W` and `Y` stand for the diphthongs eɪ, aɪ,
oʊ, aʊ and ɔɪ, and `ᵊ` and `ᵻ` for reduced vowels. A Kokoro voice reads these
codes as they are. `phonemize_string` returns the output of the engine
unchanged, with the punctuation that the text holds. `phonemize` and the
frontend remove the punctuation before the engine reads the text, as for
the other backends.

`model="mini"` loads the larger model, which reads names and rare words
better. `micro` is the default:
`get_phonemizer(Phonemizer.LEOKANI, model="mini")`.

The model files come from the Hugging Face Hub, at a fixed revision, into the
shared Hugging Face cache, from the upstream repository
`milliwattlabs/leokani-g2p` at revision `a819acc8`. Each file must have its
pinned sha256. A cached file with another sha256 is
downloaded again once, unless the Hub is offline (`HF_HUB_OFFLINE`). With no
copy that passes the check, the backend raises `ModelUnavailableError`.

| File | Source | Revision | Size | Licence |
|---|---|---|---|---|
| `leokani_g2p.py`, in the wheel | Hugging Face model `milliwattlabs/leokani-g2p`; the same file is `src/leokani_g2p/runtime.py` of github.com/Milliwatt-Labs/leokani-g2p at `df8bc119` (1.3.0) | `a819acc86471a04a01ba3d3f30f3765e4675c7ca` | 189 KB | MIT |
| `micro` model: the lexicon and three ONNX models | Hugging Face model `milliwattlabs/leokani-g2p` | `a819acc86471a04a01ba3d3f30f3765e4675c7ca` | 10.2 MB | CC BY 4.0 |
| `mini` model, in `mini/` | Hugging Face model `milliwattlabs/leokani-g2p` | `a819acc86471a04a01ba3d3f30f3765e4675c7ca` | 10.8 MB | CC BY 4.0 |

Credit the engine as: Leokani G2P by Milliwatt Labs (milliwattlabs.com).

The backend owns no stage, so the frontend runs its normalise stage first.
Leokani G2P then runs its own text rules on the result, which read numbers,
money, dates, times, units and web addresses. `identity(lang)` gives a
`revision` that is `scriptconv==X`. It holds no hash, so it does not change
with the model revision or the model files.

Limits:

- Leokani G2P reads American English only. A tag must resolve to `en-US`, or
  to a lect of it such as `en-US-x-nyc`. A bare `en` is British English by
  the default-region rule, so it is refused with `UnsupportedLanguageError`.
- The engine reads a number word with a hyphen, such as `ninety-nine`, as one
  word with one stress: `nˈIntinˈIn`. Its own text rules write `99` as two
  words, `nˈInti nˈIn`. A normaliser that writes hyphens, as text2spoken
  does, gives the first form.
- When the engine reads the digits itself, `at 14:30` reads as "fourteen
  thirty", and `fell to -5 degrees` reads the sign as "dash". Normalise such
  text first.

## NeMo IPA, American English

`Phonemizer.NEMO_IPA` gives the symbols that NVIDIA NeMo's English `IpaG2p`
gives to the Magpie TTS `english_phoneme` sub-tokenizer. A caller that
indexes an English Magpie voice maps each character of the string to a token
id. The backend follows NeMo at commit `fd6a8775` (tag v3.0.0) and needs no
NeMo or torch package. The module docstring of `scriptconv/phonemizers/nemo_ipa.py`
names the NeMo files, and `scriptconv/phonemizers/_thirdparty/nemo/NOTICE`
holds the credit that the Apache License asks for. Install the backend with
`pip install scriptconv[en-phonemizers]`.

```python
from scriptconv.phonemizers import Phonemizer, get_phonemizer

nemo = get_phonemizer(Phonemizer.NEMO_IPA)
nemo.phonemize_string("She read the lead sheet at the café.", "en-US")
# 'ˈʃi READ ðə LEAD ˈʃit ˈæt ðə kəˈfeɪ.'
```

A word of the dictionary gives its first pronunciation. A heteronym, such as
`read` and `lead` above, and a word that the dictionary lacks give upper-case
letters. A hyphen splits a word that the dictionary lacks, and each part is
looked up alone. A word with `'s` or `s` after a dictionary word takes `s`,
`z` or `ɪz`. An accent is removed first. Digits stay digits. The punctuation
of the vocabulary stays, and a character that the vocabulary lacks is dropped,
as in NeMo. A space stays, also two in a row, except at the end.
The output has no random choice: NeMo keeps a word as letters with a
probability only while it trains, and this backend has no such parameter.

The two data files come from the Hugging Face Hub, at a fixed revision, into
the shared Hugging Face cache, from `Phoonnx/magpietts-multi-357m-unicode` at
revision `a0e169ad`. They are the copies that the Magpie TTS checkpoint holds.
The dictionary is not byte-identical to the copy in the NeMo tree (sha256
`7ea5c4c2` against `dd0927ff`): the two differ only in the order of the two
readings of `A`, and the pin follows the checkpoint. Each file must have its
pinned sha256. Pass `dictionary=` or `heteronyms=` to read a local file
instead.

| File | Source | sha256 | Size |
|---|---|---|---|
| `ipa_cmudict-0.7b_nv23.01.txt` | `assets/tokenizer/dc7d60d6b15a4651b21c9ca2932b62c6_ipa_cmudict-0.7b_nv23.01.txt` | `7ea5c4c2c59cc780748b24d4ab60bd689779c4ac4ea7e27c0a8c3e20f300c0fa` | 3.1 MB |
| `heteronyms-052722` | `assets/tokenizer/61d57a4ccb064d1e8e3d9f871c571932_heteronyms-052722` | `b701909aedf753172eff223950f8859cd4b9b4c80199cf0a6e9ac4a307c8f8ec` | 1.6 KB |

The backend owns no stage. `identity(lang)` gives a `revision` that is
`scriptconv==X`. It holds no hash, so it does not change with the two data
files.

Limits:

- The backend reads American English only. A tag must resolve to `en-US`, or
  to a lect of it. A bare `en` is British English by the default-region rule,
  so it is refused with `UnsupportedLanguageError`.
- NeMo raises `IndexError` for any text whose kept symbols are only spaces,
  such as `½ ¼ ¾`. The backend gives an empty string.
- The backend does not write numbers, dates or symbols as words. Normalise
  such text first.
- `phonemize_string` returns the symbol string with its punctuation.
  `phonemize` and the frontend remove the punctuation before the backend
  reads the text.

---
[← Prev](backends-multilingual.md) · [Home](index.md) · [Next →](backends-europe.md)
