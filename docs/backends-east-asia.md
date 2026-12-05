# Backends for East and Southeast Asian languages

<!-- agent-hint
covers: the Chinese, Japanese, Korean, Thai and Vietnamese backends, and the F5-TTS token backends
source: scriptconv/phonemizers/zh.py, g2pw.py, ja.py, openjtalk_engine.py, ko.py, f5tts.py, vi.py
generated: yes for the table between the family markers, by scripts/backend_table.py. Edit the registry or the family map and run the script, not the output
verify: python scripts/backend_table.py --check && python scripts/check_doc_page.py docs/backends-east-asia.md
see: docs/backends.md, docs/offline.md, docs/notation.md
-->

This page lists the backends for Chinese, Japanese, Korean, Thai and Vietnamese. It also holds the two F5-TTS backends, which give the tokens of a character vocabulary.

```python
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer

get_phonemizer(Phonemizer.G2PW, Alphabet.PINYIN).phonemize_string("你好", "zh")   # 'n i 3 h ao 3'
```

## Backends

The table lists each backend of this family. [backends.md](backends.md) lists all of them.

<!-- family:start -->
| Backend | Class | Extra | Package | Since | Language default |
|---|---|---|---|---|---|
| `misaki_ja` | `MisakiJaPhonemizer` | `misaki` | scriptconv-copyleft | 0.0.3a12 |  |
| `misaki_zh` | `MisakiZhPhonemizer` | `misaki` | scriptconv-copyleft | 0.0.3a12 |  |
| `misaki_ko` | `MisakiKoPhonemizer` | `misaki` | scriptconv-copyleft | 0.0.3a12 |  |
| `misaki_vi` | `MisakiViPhonemizer` | `misaki` | scriptconv-copyleft | 0.0.3a12 |  |
| `openjtalk` | `OpenJTalkPhonemizer` | `ja-phonemizers` | scriptconv | 0.0.3a12 |  |
| `openjtalk_prosody` | `OpenJTalkProsodyPhonemizer` | `ja-phonemizers` | scriptconv-copyleft | 0.0.4a142 |  |
| `cutlet` | `CutletPhonemizer` | `ja-phonemizers` | scriptconv | 0.0.3a12 |  |
| `pykakasi` | `PyKakasiPhonemizer` | `ja-phonemizers` | scriptconv-copyleft | 0.0.3a12 |  |
| `tltk` | `TLTKPhonemizer` | `th` | scriptconv-copyleft | 0.0.4a142 |  |
| `viphoneme` | `VIPhonemePhonemizer` | `vi` | scriptconv-nonfree | 0.0.3a12 |  |
| `g2pk` | `G2PKPhonemizer` | `ko` | scriptconv-copyleft | 0.0.3a12 |  |
| `kog2p` | `KoG2PPhonemizer` | `ko` | scriptconv-copyleft | 0.0.3a12 |  |
| `g2pc` | `G2pCPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.3a12 |  |
| `g2pm` | `G2pMPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.3a12 |  |
| `g2pw` | `G2PWPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.4a103 |  |
| `pypinyin` | `PypinyinPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.3a12 |  |
| `xpinyin` | `XpinyinPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.3a12 |  |
| `jieba` | `JiebaPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.3a12 |  |
| `f5tts_char` | `F5TTSCharPhonemizer` | `phonemizers` | scriptconv | 0.0.4a110 |  |
| `f5tts_pinyin` | `F5TTSPinyinPhonemizer` | `zh-phonemizers` | scriptconv | 0.0.4a110 |  |
<!-- family:end -->

## Output of each backend

| Backend | Output |
| --- | --- |
| `openjtalk_prosody` | OpenJTalk IPA with the accent marks `↑ ↓ #` |
| `tltk` | Thai IPA with a tone digit for each syllable, in the `th` extra |
| `viphoneme` | Vietnamese IPA, on Python below 3.12 only |

## g2pW, Mandarin pinyin symbols

`Phonemizer.G2PW` reads Mandarin with g2pW (Chen et al., "g2pW: A Conditional
Weighted Softmax BERT for Polyphone Disambiguation in Mandarin", INTERSPEECH
2022). A BERT model reads each polyphonic character in the context of its
sentence, and tables give the reading of the other characters. The model runs
on onnxruntime, with no torch. Simplified and traditional characters both
read. The converter comes from g2pW, and its numpy batches and prediction
loop follow Piper's torch-free port (`src/piper/g2pw_onnx.py` of
github.com/OHF-Voice/piper1-gpl at `d76f335`, Apache-2.0 as its header
states). Install the backend with `pip install scriptconv[zh-phonemizers]`.

The output alphabet is `Alphabet.PINYIN`. A syllable gives three symbols:
the initial, the final and the tone digit 1 to 5. A syllable with no initial
takes `Ø`, and a final writes ü as `v`. Five rows of the g2pW reading table
do not split into an initial and a final of `SYMBOLS`. `n` and `ê` give one
symbol, the syllable with its tone digit, such as `n2`. `hm`, `hng` and `ng`
give `h m`, `h ng` or `n g` and the tone digit, and `m`, `ng` and `g` are not
finals. A space and the marks
`。 . ？ ? ！ ! — … 、 ， , ： : ； ;` stay as symbols, so the backend ignores
`keep_punctuation`. A lowercase Latin letter that is also a symbol, such as
`a` or `b`, stays too. `phonemize_string` joins the symbols with a space.

```python
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer

g2pw = get_phonemizer(Phonemizer.G2PW, Alphabet.PINYIN)
g2pw.phonemize("银行在哪里？", "zh")
# [['y', 'in', '2', 'h', 'ang', '2', 'z', 'ai', '4', 'n', 'a', '3', 'l', 'i', '3', '？']]
g2pw.phonemize("我要去行走。", "zh")
# [['w', 'o', '3', 'y', 'ao', '4', 'q', 'u', '4', 'x', 'ing', '2', 'z', 'ou', '3', '。']]
```

The backend does not read digits, and a digit gives no symbol. Numbers,
dates and units belong to the normalisation stage, which runs before the
backend. Another number, such as `Ⅻ` or `½`, gives no symbol either, and nor
does a letter that has no reading: a Latin letter of either case (`ibm` and
`IBM` alike), `İ`, or a Cyrillic letter. The backend logs a warning that names
each run of these characters, and adds the note on the normalisation stage
when a run holds a number:

```python
g2pw.phonemize("他跑了3000米，花了15分钟。", "zh")
# [['t', 'a', '1', 'p', 'ao', '3', 'l', 'e', '5', 'm', 'i', '3', '，', 'h', 'ua', '1', 'l', 'e', '5', 'f', 'en', '1', 'zh', 'ong', '1', '。']]
```

The call logs this warning:

```text
g2pW gives no symbol for '3000', '15' in '他跑了3000米，花了15分钟。'; numbers belong to the normalisation stage
```

With `strict=True` (`FrontendConfig.strict`, or the backend's `strict`
field), the backend raises `UnreadTextError` instead, and its `unread` field
holds the runs, here `('3000', '15')`. Punctuation that is not a symbol, such
as `《》`, gives no symbol and no warning.

| File | Source | Revision | Size | Licence |
|---|---|---|---|---|
| `g2pw.tar.gz`: the ONNX model, `config.py` and the character lists | Hugging Face dataset `rhasspy/piper-checkpoints`, `zh/zh_CN/_resources/` | `581dcfb1856912507627724d4ab2817a20e889ca` | 113 MB | MIT (dataset card); the g2pW weights are Apache-2.0 |
| `tokenizer.json` | Hugging Face model `google-bert/bert-base-chinese` | `8f23c25b06e129b6c986331a13d8d025a92cf0ea` | 269 KB | Apache-2.0 |
| Three reading tables, in the wheel | github.com/GitYCC/g2pW, `g2pw/` | `b9328ce8129c4717a70f16a2688542a0197541dd` | 1.9 MB | Apache-2.0 |

## F5-TTS text tokens

An F5-TTS voice reads the tokens that the inference code of its project gives,
from a vocabulary of characters. Two backends give those tokens. Each reads a
whole sentence with its capitals, quotes and every mark, so the frontend adds
no clause symbol and `keep_punctuation` changes nothing.

`Phonemizer.F5TTS_PINYIN` gives the tokens of `convert_char_to_pinyin` in
`src/f5_tts/model/utils.py` of SWivid/F5-TTS at commit `600e5fd`, which F5-TTS
v1 Base and its fine-tunes read. rjieba cuts the text into words. Each hanzi
gives a space and its pinyin syllable in the TONE3 style of pypinyin, with tone
sandhi. A syllable in the neutral tone has no digit, as `men` below shows.
Every other character stays as itself. `;` becomes `,`, and curly
quotes become straight quotes. A word of more than one ASCII character follows
a space, unless the token before it is a space, `:`, `'` or `"`. Install it
with `pip install scriptconv[zh-phonemizers]`.

`Phonemizer.F5TTS_CHAR` gives one token for each character. Habibi-TTS
(SWivid/Habibi-TTS at `9274498`) and SILMA TTS (silma-ai/silma-tts at
`2816b5a`) pass the text to the model as it is, so their voices read these
tokens.

```python
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer

f5 = get_phonemizer(Phonemizer.F5TTS_PINYIN, Alphabet.UNICODE)
f5.phonemize_to_list("我们用iPhone打电话。", "zh")
# [' ', 'wo3', ' ', 'men', ' ', 'yong4', ' ', 'i', 'P', 'h', 'o', 'n', 'e', ' ', 'da3', ' ', 'dian4', ' ', 'hua4', '。']
```

`tests/data/f5tts_parity.jsonl` holds the tokens of the upstream functions for
151 texts, and the tests compare both backends with them. The port of
`convert_char_to_pinyin` carries the MIT licence of F5-TTS in
`scriptconv/phonemizers/_thirdparty/LICENSE.f5tts`.

## OpenJTalk

The OpenJTalk backend runs on pyopenjtalk-plus with onnxruntime, which the
`ja-phonemizers` extra installs. pyopenjtalk installs the same `pyopenjtalk`
module with another dictionary and other accent rules, and pyopenjtalk-plus
without onnxruntime reads 何時 as なにじ. So the backend reads the RECORD of
each installed distribution and refuses, with an `ImportError` that names the
fix, an install where pyopenjtalk owns the module or where onnxruntime does not
import. The check is `scriptconv.phonemizers.openjtalk_engine.require_pyopenjtalk_plus`.
The pyopenjtalk-plus wheel holds the OpenJTalk dictionary, so the first use
needs no network. The backend writes kana or Hepburn romaji, so it takes
`Alphabet.KANA` or `Alphabet.HEPBURN`:

```python
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer

get_phonemizer(Phonemizer.OPENJTALK, Alphabet.KANA).phonemize_string("何時ですか", "ja")  # 'ナンジデスカ'
```

pyopenjtalk reads the variable `OPEN_JTALK_DICT_DIR` when it imports, and opens
that dictionary in place of the bundled one at its first reading. The readings
then change while the identity still names pyopenjtalk-plus. So the backend
also refuses, with an `ImportError`, any value of `OPEN_JTALK_DICT_DIR` but the
absolute path of the bundled dictionary. The check compares the text of the
path, because pyopenjtalk opens the value later: a relative path, or a link to
the bundled dictionary, can point at another dictionary by then, so both are
refused. A path with a `..` component is refused too, because the system
applies `..` after it follows a link, so `/a/link/../b` can name a directory
that `/a/b` does not.

```bash
OPEN_JTALK_DICT_DIR=/usr/share/open_jtalk/dic python -c "
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
get_phonemizer(Phonemizer.OPENJTALK, Alphabet.KANA)"
```

```text
ImportError: The OpenJTalk phonemizer reads the dictionary of pyopenjtalk-plus, but OPEN_JTALK_DICT_DIR is '/usr/share/open_jtalk/dic', not '.../site-packages/pyopenjtalk/dictionary'. Unset OPEN_JTALK_DICT_DIR, then start Python again.
```

---
[← Prev](backends-europe.md) · [Home](index.md) · [Next →](backends-middle-east-africa.md)
