# Backends for Arabic, Hebrew, Persian and African languages

<!-- agent-hint
covers: the Arabic, Hebrew, Persian, Levantine and African backends: arbtok, the three Halabi edges, Shami, phonikud, africa-g2p and the Kabyle rules
source: scriptconv/phonemizers/ar.py, he.py, fa.py, shami.py, africa.py, ghana.py, ber.py, scriptconv-nonfree
generated: yes for the table between the family markers, by scripts/backend_table.py. Edit the registry or the family map and run the script, not the output
verify: python scripts/backend_table.py --check && python scripts/check_doc_page.py docs/backends-middle-east-africa.md
see: docs/backends.md, docs/diacritics.md, docs/notation.md
-->

This page lists the backends for Arabic, Hebrew, Persian, Levantine Arabic and the African languages. `ArbtokPhonemizer` is the Arabic default, and `PhonikudPhonemizer` is the Hebrew default.

```python
from scriptconv.phonemizers import Phonemizer, get_phonemizer

get_phonemizer(Phonemizer.MATOUB_KAB).phonemize_string("azul", "kab")   # 'æzul'
```

## Backends

The table lists each backend of this family. [backends.md](backends.md) lists all of them.

<!-- family:start -->
| Backend | Class | Extra | Package | Since | Language default |
|---|---|---|---|---|---|
| `g2pfa` | `PersianPhonemizer` | `fa` | scriptconv-copyleft | 0.0.3a12 |  |
| `phonikud` | `PhonikudPhonemizer` | `he` | scriptconv | 0.0.3a12 | `he` |
| `hebrew_ipa` | `HebrewIPAPhonemizer` | `he` | scriptconv-copyleft | 0.0.4a142 |  |
| `mantoq` | `MantoqPhonemizer` | `ar-phonemizers` | scriptconv-nonfree | 0.0.3a12 |  |
| `halabi` | `HalabiPhonemizer` | `ar-phonemizers` | scriptconv-nonfree | 0.0.4a19 |  |
| `iqra` | `IqraPhonemizer` | `ar-phonemizers` | scriptconv-nonfree | 0.0.4a19 |  |
| `shami` | `ShamiPhonemizer` | `shami` | scriptconv | 0.0.3a12 |  |
| `arbtok` | `ArbtokPhonemizer` | `ar-phonemizers` | scriptconv | 0.0.3a12 | `ar` |
| `africa_g2p` | `AfricaG2PPhonemizer` | `africa` | scriptconv-nonfree | 0.0.4a14 |  |
| `ghana_g2p` | `GhanaG2PPhonemizer` | `ghana` | scriptconv-nonfree | 0.0.4a30 |  |
| `matoub_kab` | `MatoubKabylePhonemizer` | `phonemizers` | scriptconv | 0.0.4a32 |  |
<!-- family:end -->

## Output of each backend

| Backend | Output |
| --- | --- |
| `shami` | Levantine Arabic and English IPA. `phonemize_with_language_ids` also returns a language id for each phoneme |
| `hebrew_ipa` | IPA with stress, from text that carries niqqud |

## Hebrew without niqqud

`hebrew_ipa` reads the niqqud that the text carries and adds none, so text
without niqqud gives no phonemes. Hebrew does not diacritize by default. A
caller with text without niqqud turns the diacritize stage on, for example
`frontend.phonemize(text, Stages(lang="he", diacritize=True))`, and the
phonikud model of the `he` extra then adds the niqqud.

## africa-g2p and ghana-g2p

`africa_g2p` (`AfricaG2PPhonemizer`) and `ghana_g2p` (`GhanaG2PPhonemizer`)
live in scriptconv-nonfree. The `africa` extra installs africa-g2p
(AfriSpeech/africa-g2p) from PyPI, at 0.3.5 or later. The `ghana` extra
installs ghana-g2p (GhanaNLP/ghana-g2p) with the same africa-g2p floor.
ghana-g2p loads the same installed africa-g2p, so the two backends read the
same rule tables. `identity()` gives the africa-g2p version for
`africa_g2p` and the ghana-g2p version for `ghana_g2p`.

Each africa-g2p rule table records its source in a `confidence` field. The
values `omniglot`, `high`, `medium` and `hand-verified` mean a transcription
of an Omniglot chart or of Hartell (ed.), *Alphabets of Africa* (UNESCO,
1993). Both backends serve these tables by default.

They also serve the 5 `tts-reviewed` tables of africa-g2p 0.3.5 by default:
Dagbani, Ewe, Fante, Ga and Twi. Each is an Omniglot chart with corrections
that an LLM proposed, and no native speaker has checked the corrections. The
corrected Ewe table measures closer to WikiPron Ewe than the chart it
replaces: phoneme error rate 0.4690 against 0.4948 on 247 words.

Every other value is a draft. In africa-g2p 0.3.5, 352 tables are
`llm-draft`: an LLM drafted them from corpus text, and no chart backs them.
Both backends refuse a draft table with `UnsupportedLanguageError`, and the
message names the table, its `confidence` and the africa-g2p version.
`allow_draft_rules=True` on the constructor, or as a keyword of
`get_phonemizer`, accepts the drafts:
`get_phonemizer(Phonemizer.AFRICA_G2P, allow_draft_rules=True).phonemize_string("aba", "aab")`
gives `'a b a'` from the draft table of `aab`.

The code of africa-g2p is Apache-2.0. Its rule tables have no licence grant,
and they are not for commercial use. scriptconv-nonfree states the terms in
`LICENSE.africa-g2p-data.md`.

## Three Arabic edges on the Halabi phonetiser

`mantoq`, `halabi` and `iqra` read Arabic with Nawar Halabi's
Arabic-Phonetiser (2016, CC BY-NC 4.0). None of the three is a language
default: `ArbtokPhonemizer` is the Arabic default (`LANG_DEFAULTS["ar"]`).

`Phonemizer.MANTOQ` (`MantoqPhonemizer`) runs the mantoq pipeline: digits
become Arabic number words, and then the phonetiser runs. It uses an
installed `mantoq` package, else the copy vendored in scriptconv-nonfree.
The vendored copy runs no diacritizer, so give it text with tashkeel. The default `alphabet=Alphabet.BUCKWALTER` returns the
raw mantoq inventory, the notation that published models trained on.
`Alphabet.HALABI` is the accurate name, and it returns the same string. No
separate Buckwalter transliteration step is in this pipeline, so
`BUCKWALTER` is only a second name. `Alphabet.IPA` converts through
[`halabi_to_ipa`](notation.md).

`Phonemizer.HALABI` (`HalabiPhonemizer`) calls the phonetiser directly, with
no diacritizer. **The input must have full tashkeel.** Bare text gives wrong
output, as upstream does. `Alphabet.HALABI`, the default, is the raw notation
as written: the stress and vowel digit after a vowel, and the upper-case
vowels of an emphatic context, which mantoq's own `simplify_phonemes` folds.
`Alphabet.IPA` removes the digits and converts through `halabi_to_ipa`.

`Phonemizer.IQRA` (`IqraPhonemizer`) gives the `phoneme_ref` notation of the
IqraEval shared task (Interspeech 2025, doi:10.21437/Interspeech.2025-2411:
"we employed the phonetizer introduced by Nawar Halabi"). It runs a port of
the task's own phonetiser, `phonetiser/phonetise_Arabic.py` of
Iqra-Eval/MSA_phonetiser, which writes `phoneme_ref`. That port is vendored
apart from the mantoq copy that the other two edges use. Three text
transforms run before it, each cited to its tajwid or grammar rule in
`_iqra_preprocess`: tanwin goes everywhere, the silent alif of wāw
al-jamāʿah goes, and an utterance-initial hamzat al-waṣl on the definite
article reads as hamza with fatḥa. `scripts/benchmark_iqraeval.py` measures
exact token agreement with `phoneme_ref`, and its docstring gives the method
and the result: 2,544 of 2,588 rows of the dev split (98.3%) match exactly.
`Alphabet.HALABI`, the default, gives the cleaned tokens of `phoneme_ref`.
`Alphabet.IPA` converts through [`iqra_halabi_to_ipa`](notation.md), which
keeps the emphatic-context vowels apart, as `phoneme_ref` does.

## Shami: the 88- and 90-symbol inventories

The Shami front end for Levantine Arabic and English is vendored from
Al-aminI/hams-levantine-tts under Apache-2.0. Upstream has two symbol
inventories, and the ids of a model come from one of them. The caller states
the inventory with the `inventory` parameter of `ShamiPhonemizer` or of the
vendored `TextFrontend`. The value is the symbol count of the model.

| `inventory` | Source commit | Symbols |
| --- | --- | --- |
| `88` (default) | d7a3602 | The single-speaker inventory. |
| `90` | 80d79d0 | The 88 symbols, then `sil` (id 88) and `brk` (id 89). |

With `inventory=90` the front end reads pauses from punctuation. A run of
`, ; :` becomes `sil`, and a run that holds `. ! … —` becomes `brk`. Each mark of
a spaced run such as `. . .` gives its own `brk`. At a switch between Arabic and
English, a pause takes the place of the word boundary. The front end
removes these marks before G2P, so the next word can match the lexicon. A
question mark, `?` or `؟`, gives no pause and stays on the word.

The espeak reduced vowel `ᵻ` becomes `ə` in the 90 inventory and `<unk>` in the
88 inventory. The upstream tokeniser also reads the IPA letters `s i l` and
`b r k` as the pause symbols. The 90 inventory keeps this behaviour, so its ids
match upstream. Any other value of `inventory` raises `ValueError`, also
`88.0`, `True` and `"88"`.

```python
from scriptconv.phonemizers.shami import ShamiPhonemizer, SYMBOL_TO_ID_90

phonemizer = ShamiPhonemizer(inventory=90)
phonemes, lang_ids = phonemizer.phonemize_with_language_ids("شو، هلق.", "ar")
phonemes[0]  # ['<bos>', 'ʃ', 'ˈ', 'uː', 'sil', ' ', 'h', 'l', 'ʔ', 'brk', '<eos>']
[SYMBOL_TO_ID_90[p] for p in phonemes[0]]  # [1, 35, 18, 77, 88, 4, 37, 43, 50, 89, 2]
ShamiPhonemizer(inventory="88")  # ValueError: no Shami inventory has '88' symbols
```

`ShamiPhonemizer.phonemize_segments` gives one segment per sentence, with its
`<bos>` and `<eos>` (`bounded`) and the `language_ids` stream. Through
`TextFrontend.segments`, each chunk at every size has one `<bos>` and one
`<eos>`, and its language ids stay in step with its symbols. Where two
sentences join, a space with the language id 3 (`NEUTRAL`) comes between them,
as the front end writes it between two words.

`SYMBOL_TO_ID`, `ID_TO_SYMBOL`, `VOCAB_SIZE`, `tokenize_ipa` and `encode` hold
the 88-symbol tables. `SYMBOL_TO_ID_90`, `ID_TO_SYMBOL_90` and `VOCAB_SIZE_90`
hold the 90-symbol tables, and `get_inventory(90)` gives the tokeniser and the
fold map. The two front ends share no state, so one process can use both.

---
[← Prev](backends-east-asia.md) · [Home](index.md) · [Next →](languages.md)
