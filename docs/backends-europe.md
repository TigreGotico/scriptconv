# Backends for European languages

<!-- agent-hint
covers: the Iberian, Slavic and Baltic backends: tugaphone, euskaphone, Cotovia, Mirandese, Barranquenho, the Russian backends and the Lithuanian accent backend
source: scriptconv/phonemizers/pt.py, eu.py, gl.py, mwl.py, ru.py, tinyvoca_ru.py, registry.py
generated: yes for the table between the family markers, by scripts/backend_table.py. Edit the registry or the family map and run the script, not the output
verify: python scripts/backend_table.py --check && python scripts/check_doc_page.py docs/backends-europe.md
see: docs/backends.md, docs/phonemizers.md, docs/languages.md
-->

This page lists the backends for the languages of Europe that scriptconv gives a default or a special backend. `phonemizer_for_lang` picks tugaphone for `pt`, euskaphone for `eu`, Mirandese for `mwl`, Cotovia then orthography2ipa then espeak for `gl`, and vosk then orthography2ipa then espeak for `ru`.

```python
from scriptconv.phonemizers import phonemize

phonemize("Olá mundo", "pt")   # 'ɔˈla ˈmũdu'
```

## Backends

The table lists each backend of this family. [backends.md](backends.md) lists all of them.

<!-- family:start -->
| Backend | Class | Extra | Package | Since | Language default |
|---|---|---|---|---|---|
| `espeak_lt_accent` | `EspeakLithuanianAccentPhonemizer` | `espeak` | scriptconv-copyleft | 0.0.4a140 |  |
| `mwl_phonemizer` | `MirandesePhonemizer` | `o2i` | scriptconv | 0.0.3a12 | `mwl` |
| `tugaphone` | `TugaphonePhonemizer` | `pt-phonemizers` | scriptconv | 0.0.3a12 | `pt` |
| `cotovia` | `CotoviaPhonemizer` | `gl` | scriptconv-copyleft | 0.0.3a12 | `gl` |
| `ahotts` | `AhoTTSPhonemizer` | `eu` | scriptconv-copyleft | 0.0.3a12 |  |
| `tiny_vanya` | `TinyVanyaPhonemizer` | `espeak` | scriptconv-copyleft | 0.0.4a198 |  |
| `vosk` | `VoskPhonemizer` | `phonemizers` | scriptconv | 0.0.4a10 | `ru` |
| `tinyvoca_ru` | `TinyVocaRuPhonemizer` | `stress` | scriptconv | 0.0.4a197 |  |
| `euskaphone` | `EuskaphonePhonemizer` | `eu` | scriptconv | 0.0.3a12 | `eu` |
| `barranquenho` | `BarranquenhoPhonemizer` | `o2i` | scriptconv | 0.0.3a12 |  |
<!-- family:end -->

## Output of each backend

| Backend | Output |
| --- | --- |
| `espeak_lt_accent` | Lithuanian espeak-ng IPA with the three pitch accents `ˈ`, `ˌ`, `ˋ` from the stress dictionary of Reginutė, in the `espeak` extra |
| `tiny_vanya` | Russian IPA of the Tiny Vanya frontend: espeak-ng ru with the Tiny Vanya stress corrections, and English words read by dizione, in the `espeak` extra. `phonemize_tokens` also returns the symbol ids and the stress stream |
| `vosk` | The vosk-tts inventory, `Alphabet.VOSK`. The pronunciation dictionary of the voice goes in as `model=` |
| `mwl_phonemizer`, `barranquenho` | The orthography2ipa specs `mwl`, `mwl-x-sendim`, `mwl-x-ifanes` and `ext-PT-x-barranco` |

## tiny-voca-ru, Russian

`Phonemizer.TINYVOCA_RU` gives the IPA phones that the tiny-voca-ru voice
reads, one phone for each token. The G2P rules, the exception lexicon, the
61-symbol inventory and the tokenizer of
[tiny-voca-ru](https://github.com/yilbegan/tiny-voca-ru), Apache-2.0, are
vendored under `scriptconv/phonemizers/_thirdparty/tiny_voca_ru/` from commit
`ce5da767`, with its `LICENSE` and `NOTICE`. The text normaliser, the stress
dictionary and the homograph model of tiny-voca-ru are not vendored. Install
the backend with `pip install scriptconv[stress]`.

```python
from scriptconv.phonemizers import Phonemizer, get_phonemizer

ru = get_phonemizer(Phonemizer.TINYVOCA_RU)
ru.phonemize_string("Дом стоит.", "ru")
# 'dˈom stɐˈit'
```

The stressonnx `ruaccent` model puts a `+` before the stressed vowel of each
word. The rules of tiny-voca-ru then read the marks: `ё` has no mark, a word
of one vowel takes a mark, a clitic such as `на` or `-то` takes none, and
`не` before `был`, `было` or `были` takes the stress. `model=` names another
stressonnx model. The backend owns the `diacritize` stage.

With `tokens=True`, each sentence is a bounded segment of the voice's tokens,
`<bos>`, the phones with `<sp>` between two words, the clause marks, and
`<eos>`. The segment has an `ids` stream, the index of each token in the
inventory, and a `stress` stream, 1 for a stressed vowel and 0 for each other
token.

Limits:

- The backend does not write numbers, dates or symbols as words. Normalise
  such text first, for example with text2spoken `ru`.
- The upstream G2P tests give 480 rows of stressed text. The vendored rules
  give all 480. When ruaccent puts the stress on the text without marks, 465
  rows agree. `tests/test_phonemizers_tinyvoca_ru.py` lists the other 15.

---
[← Prev](backends-english.md) · [Home](index.md) · [Next →](backends-east-asia.md)
