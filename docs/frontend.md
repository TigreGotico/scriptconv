# From text to phonemes, `scriptconv.frontend`

<!-- agent-hint
covers: every option of TextFrontend: the stage order, whole-text backends, chunk sizes, inline blocks, configuration, stages, methods, failures and the identity
source: scriptconv/frontend.py, scriptconv/parts.py (Phonemes, parts_of), scriptconv/corrections.py, scriptconv/phonemizers/segments.py (Segment, UnreadRun), marks.py (join_sentences), errors.py (the error classes), identity.py (PhonemizerIdentity)
generated: no
verify: python scripts/check_doc_page.py docs/frontend.md
see: docs/stack.md, docs/phonemizers.md, docs/ovos.md
-->

`TextFrontend` takes text to phonemes for a voice. It joins the text stages and
a phonemizer backend in one fixed order, and every method runs that order. A
TTS stack builds one frontend when it loads a voice, and calls it for each
text.

```python
from scriptconv.frontend import FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers import Phonemizer

frontend = TextFrontend(FrontendConfig("pt-PT", Phonemizer.ESPEAK))
frontend.phonemize("Olá mundo. Tenho sede.")
# [['ɔ', 'l', 'ˈ', 'a', ' ', 'm', 'ˈ', 'u', '̃', 'ŋ', 'd', 'ʊ'], ['t', 'ˌ', 'e', 'ɲ', 'ʊ', ' ', 's', 'ˈ', 'e', 'd', 'ɨ']]
```

The frontend needs the `phonemizers` extra, and the extra of its backend.

## The order of the stages

Every method reads the text first and cuts it into chunks after, in this
order:

1. Split out inline `[[phonemes]]` blocks. No stage reads the text inside a
   block, and its symbols go into the output as written.
2. Run the normalisation hook on the whole text, if the configuration sets
   one.
3. Apply casing, if the call sets a casing function and the backend does
   not own `normalize`.
4. Cut the normalised text at its blank lines, then into sentences, or into
   clauses at `CLAUSE` size.
5. For each sentence or clause, lazily: diacritize, then run the backend. The
   backend cuts a sentence into clauses and writes the clause symbols.
6. Group the sentences into chunks of the size that the call sets, and join
   the sentences of a chunk by one rule.

A sentence split on raw text cuts at full stops that belong to the reading.
With `text2spoken` as the hook, `Prof. Smith arrived.` reads as
`Professor Smith arrived.`. Read sentence by sentence after a split that cuts after
`Prof.`, it reads as `Professor. Smith arrived.`, so the split runs after the
hook. Step 5 stays lazy, so a long text starts to speak before its last
sentence is read.

A backend that owns `normalize` reads the text with its own rules, so the
split sees the text as written. Such a backend names the cuts that are not
sentence ends in `continues_sentence(before, after, lang)`, and
`split_sentences(text, lang)` gives the sentences without those cuts.
`tugaphone` reads an abbreviation with the words around it, so its backend
keeps these texts as one sentence:

| Text | Reads as |
| :--- | :--- |
| `Moro no apto. 31.` | "Moro no apartamento trinta e um." |
| `Veja a pág. 12 do manual.` | "Veja a página doze do manual." |
| `O depto. de vendas fica no bl. B.` | "O departamento de vendas fica no bloco B." |

The cut stays in `Chegou cedo. 31 pessoas vieram.`, because `cedo` is not an
abbreviation, and in `A empresa Ltda. Fechou ontem.`, because a capital after
an abbreviation starts a sentence.

Each stage, the hook, casing and the diacritizer, reads its text without the
whitespace at the edges, and the frontend puts that whitespace back around
the result. So a diacritizer that marks the last letter of `عندي ` before a
block marks the `ي`, not the space after it.

A backend can own a stage. It then runs that stage itself, and the frontend
skips it. A backend can own `normalize`, `diacritize` or both. Tugaphone owns
`normalize` and `diacritize`, Arbtok owns `diacritize`, and dizione and
euskaphone own `normalize`. The normalisation hook
runs for every backend that does not own `normalize`, because the caller
chooses it.

A backend can name the language of each script in its text with
`script_languages`, for example `{"Latn": "en"}`. When the hook is
`spoken_normalizer()`, the frontend gives this map to
`text2spoken.normalize` as `NormalizationParams.script_languages`. Each run of
a mapped script then reads in its own language, and the rest reads in the
frontend language. Shami declares `{"Latn": "en"}`, so in `apc` text an
English run reads its numbers in English. Another hook gets no map.

## Backends that read whole text

A backend that owns `normalize` reads the text with its own rules, so the
frontend cannot cut the text for it. Such a backend sets
`reads_whole_text = True` and gives `phonemize_segments(text, lang)`. It reads
the whole text once and reports one `Segment` per clause or sentence, in
reading order. A segment holds:

- its phonemes,
- the clause symbol of the mark that ends it,
- whether it ends a sentence, and whether a paragraph break follows it,
- the side streams of the backend, such as stress, in step with the phonemes,
- whether its phonemes start and end with the backend's start and end
  symbols (`bounded`), as `<bos>` and `<eos>`.

The frontend groups the segments into chunks at every size, and writes the
clause symbol of each segment by the rules of
[the clause tokens](backends-english.md#dizione-american-english). Where two bounded segments join, the
inner end and start symbols go, with their stream values. A bounded segment
holds its own marks, so the frontend writes no clause symbol into it, and the
segment's mark only tells that it ends in one. Where no mark ends the first
of two bounded segments, the backend's word break comes between them.
`TextFrontend.segments` gives each chunk as a `Segment`, with the streams in
step with its symbols. A word break that the frontend adds takes the values
of the backend's `word_break()`, and a clause symbol or a block's symbol
takes 0 in every stream. dizione reads whole text, and with
`DizionePhonemizer(tokens=True)` its segments are its own tokens, so a voice
gets the ids and the stress of each chunk:

```python
from scriptconv.phonemizers.dizione import DizionePhonemizer

frontend = TextFrontend(FrontendConfig("en-US"), DizionePhonemizer(tokens=True))
[(s.phonemes, s.streams["ids"]) for s in frontend.segments("Hi, Bob.", Stages(chunk="clause"))]
# [(('<bos>', 'h', 'aɪ', ',', '<eos>'), (1, 31, 60, 5, 2)), (('<bos>', 'b', 'ɑː', 'b', '.', '<eos>'), (1, 18, 53, 18, 6, 2))]
```

A model that reads one sentence per call takes `segments(text, stages,
join_sentences=True)`. The bounded clauses of one sentence then come as one
segment, with the inner end and start symbols gone and the streams in step.
A segment that is not bounded, or has no phonemes, passes as it is. The
join is lazy: a joined sentence comes as soon as its last clause is read.

```python
clause = Stages(chunk="clause")
len(list(frontend.segments("Hi, Bob. Bye, Bob.", clause))), len(list(frontend.segments("Hi, Bob. Bye, Bob.", clause, join_sentences=True)))
# (4, 2)
[(s.phonemes, s.streams["ids"]) for s in frontend.segments("Hi, Bob.", clause, join_sentences=True)]
# [(('<bos>', 'h', 'aɪ', ',', 'b', 'ɑː', 'b', '.', '<eos>'), (1, 31, 60, 5, 18, 53, 18, 6, 2))]
```

A whole-text read has a size limit, `FrontendConfig.whole_text_limit`. Its
default is `WHOLE_TEXT_LIMIT`, 1,750 characters, and `None` turns it off. Above the limit, the
frontend first cuts the text at its paragraph breaks (one or more blank
lines), and never at a guessed sentence end. A paragraph break then ends a
sentence. The limit keeps one read of the slowest whole-text backend under
100 ms, from the timing of `scripts/time_owner_backends.py` on prose and on a
text dense in dates and prices, both with a new backend per call and with one
backend read again and again, as a server reads it. Its output is in
`scripts/time_owner_backends.txt`. The limit bounds the read only: a full
garbage collection of the process can fall inside one call and add to it.

An owner of `normalize` that cannot report its marks keeps
`reads_whole_text = False`. The frontend then cuts the text into sentences as
written, and the backend reads each sentence alone.

An owner of `normalize` gets no casing, and the frontend logs one warning
when a call sets one. Casing would change the text before the backend
normalises it. Tugaphone reads `15h30` as a time and `XIX` as a numeral, but
it does not read `15H30` in capitals as a time, nor `xix` in lower case as a
numeral.

## Chunk size

`Stages(chunk=...)` sets what `phonemize_lazy` gives in one step:

| `Chunk` | A chunk is | Use |
| --- | --- | --- |
| `SENTENCE` (default) | One sentence | Live speech |
| `CLAUSE` | One clause | Faster first audio on long sentences |
| `PARAGRAPH` | The text between blank-line breaks | Fewer false sentence ends |
| `NONE` | The whole text | Offline rendering and dataset work |

`chunk` takes a `Chunk` or its value, such as `"clause"`. Any other value
raises `ValueError`:

```python
Stages(chunk="word")  # ValueError: chunk 'word' is not one of 'sentence', 'clause', 'paragraph', 'none'
```

The stage order is the same at every size: the frontend reads the whole text
first, then cuts it into sentences, and a chunk is a sentence, a clause, the
sentences of a paragraph, or every sentence. One rule joins two pieces at every
size, the rule of the clause tokens: a piece that ends in a clause symbol, or
in a space, joins the next one with no space, and any other piece takes one
space. Inside a sentence, a clause symbol with another clause after it takes
a space after it, as `olá, ` below shows. No chunk starts with a space. So the
chunks of every size, joined by this rule, are the result of
`phonemize_flat`, and at `NONE` size the one chunk is that result:

```python
frontend = TextFrontend(FrontendConfig("pt", Phonemizer.GRAPHEMES, keep_punctuation=True))
text = "Olá, tudo bem? Sim.\n\nAté logo."
[''.join(c) for c in frontend.phonemize(text)]                             # ['olá, tudo bem?', 'sim.', 'até logo.']
[''.join(c) for c in frontend.phonemize(text, Stages(chunk="clause"))]     # ['olá, ', 'tudo bem?', 'sim.', 'até logo.']
[''.join(c) for c in frontend.phonemize(text, Stages(chunk="paragraph"))]  # ['olá, tudo bem?sim.', 'até logo.']
[''.join(c) for c in frontend.phonemize(text, Stages(chunk="none"))]       # ['olá, tudo bem?sim.até logo.']
''.join(frontend.phonemize_flat(text))                                      # 'olá, tudo bem?sim.até logo.'
```

The examples show each chunk as a string. The frontend cuts the normalised
text at each blank line before it cuts sentences. So a blank line ends a
paragraph, and a sentence, whatever comes before it: a title with no mark, a
`!`, a `:`, a `;`, an ellipsis, or a closing quote or bracket. The hook reads
the whole text before the cut, so a mark that belongs to the reading reads as
in the whole text. An inline block ends no paragraph: the paragraph runs on
across it to the next blank line.

dizione reads whole text, and it reads a blank line as a space. It ends a
paragraph only at a `.`, `?` or `!` that a blank line follows. After a `:`, a
`;`, an ellipsis or a title, the paragraph runs on to the next blank line that
follows a sentence end. A full stop that belongs to the reading, as in
`Call Dr.\n\nSmith now.`, ends no paragraph.

At `CLAUSE` size, the backend reads each clause alone. A backend that reads a
word by the word after it, as orthography2ipa does at a word boundary, can
read the last word of a clause another way.

A backend that writes its own output, and so overrides `phonemize_lazy` or
`phonemize_to_list`, appends no clause symbol: its marks join as any other
symbol.

The frontend calls `phonemize_segments` on each sentence or clause of a
backend that does not read whole text. By default a segment is a sentence of
`phonemize_lazy`. Shami overrides it: each sentence is a bounded segment, with
its own `<bos>` and `<eos>` and a `language_ids` stream. So each chunk has one
`<bos>` and one `<eos>` at every size. Where the frontend joins two sentences,
the inner pair goes with its language ids, and a space with the language id
of a space comes between them, as Shami reads the two sentences in one call.

An inline block in a chunk of bounded segments goes inside the chunk's start
and end symbols. The backend writes the marks of such a chunk, so the
frontend reads no mark around the block. Its word break, such as dizione's
`<sp>` in token mode, comes before the block where the text has whitespace
and the chunk does not end in a mark, and after the block where the text has
whitespace or a mark. A word break never comes right before the end symbol:
the text after a block starts a new sentence, so a sentence chunk that ends in
a block ends in the block's symbols. A closing mark after a block, right
after it or after whitespace, closes the block's sentence, so the symbol that
the backend writes for it goes with the block, in place of the word break,
and the next chunk starts with a word. A block before the first text takes
the start and end symbols of the text after it. A text that holds only blocks
gives no start and end symbols, because the backend reads no text.

A closing mark is `|` or a mark of the Unicode categories that end or close
(Po, Pe, Pf), such as `.`, `…`, `?`, `)` or `”`. A symbol that the backend's
mark table shows as a word is not a mark, and the run of marks stops before
it: dizione's token mode reads `%`, `&`, `@` and `§` as words, while vosk
writes `%` as a mark. After whitespace, a quote or apostrophe glued to the
next word opens that word and stays with it, as in `[[ab]] "Go"` or
`[[ab]] ’tis`.

A second run of marks after whitespace also closes the block's sentence, as
in `Wait [[ab]]) ; go now.` or `Wait [[ab]]) ;go now.`. It goes with the block
too: dizione's token mode gives `<bos> w eɪ t <sp> a b ) ; <eos>` and
`<bos> ɡ oʊ <sp> n aʊ . <eos>`, as it reads `Wait x) ; go now.` with `x`.
Where a word follows, that run ends before a quote, an apostrophe, `¡`, `¿`
or an ellipsis, also in a compatibility form such as `＂` or `︙`. dizione
starts a clause with such a mark after whitespace, so `Wait [[ab]]. " go now.`
gives `<bos> w eɪ t <sp> a b . <eos>` and `<bos> " ɡ oʊ <sp> n aʊ . <eos>`.
dizione reads `x. :')) go` with `. )`, so `Wait [[ab]]. :')) go now.` starts
its next chunk with `)`, the mark after the apostrophe. A run also ends before
`-` and `^`, so in `Wait [[ab]])-:go now.` the `:` starts the next chunk.

This has a limit. A backend can keep such a mark with the word before it.
dizione does so after `)`, after `"` and `…`, and at `sentence` size after
`,`, `;` and `:`. vosk does so after every mark but `.` and `?`, so also
after `!`, as in `Жди [[ab]]! " иди сейчас.`. In each of these cases the mark
still starts the next chunk, because the frontend does not know the
backend's own cut. Where a block follows the marks and no word comes between
them, the mark goes with the block before, so that no backend loses it.

The backend's mark table, `mark_symbols(marks)`, tells which symbols it writes
for the marks after a word, such as dizione's `…` for `...`. The frontend
writes the symbols of the table, and it removes the symbols that the backend
wrote for the marks at the start of the next chunk. So where the backend reads
no word after the marks, before the next block or at the end of the text, the
marks are not lost: `Wait [[ab]].` gives `a b . <eos>` in dizione's token
mode. A backend with no table gives no mark there. The table also writes a
quote that opens the next word in place of the word break, as the backend
does after a word: `Wait [[ab]] "Go."` gives `a b " ɡ oʊ` in dizione's token
mode.

The backend can read the marks in another way where a word follows them.
So the frontend asks the table again, for the marks with the text after them
up to the end of the next word. It writes the mark symbols at the start of
that read. It removes from the start of the next chunk each symbol that the
backend writes for one of the marks, also where that read drops the symbol.
dizione drops `);` at the end of a text as an emoticon, but it reads
`x.);5 go` with `. ) ;`, so `Wait [[ab]].);5 go.` ends its first chunk in
`a b . ) ; <eos>`, and the next chunk starts with `f aɪ v`. dizione drops
`;*` alone, but it reads `x;* go` with `;`, so `Wait [[ab]];* go now.` ends
its first chunk in `a b ; <eos>`. dizione drops the whole of `:'))` in
`x:')) go`, so `Wait [[ab]]:')) go now.` gives `a b <eos>` and
`<bos> ɡ oʊ <sp> n aʊ . <eos>`. dizione reads `x .5`, `x != y` and `x:( go`
with no mark, because the decimal point, the operator and the emoticon
belong to the text after them. So `The rate fell by [[ab]] .5 percent.` gives
`<bos> ð ə <sp> ɹ eɪ t <sp> f ɛ l <sp> b aɪ <sp> a b <eos>` and
`<bos> p ɔɪ n t <sp> f aɪ v <sp> p ɚ s ɛ n t . <eos>`.

A backend can still cut inside a chunk that is too long for its own limit.

## Phonemes as data

`Phonemes` holds phoneme symbols that no stage reads. A text is a `str` or a
sequence of parts, and a part is a `str` or `Phonemes`. `parts_of` reads a
`str` with `[[...]]` blocks into parts. A `str` part of a sequence has no
blocks: its brackets are text. `prepare` of a sequence returns a list of parts.

```python
from scriptconv.frontend import FrontendConfig, Phonemes, TextFrontend, parts_of
from scriptconv.phonemizers import Phonemizer

codepoints = TextFrontend(FrontendConfig("en", Phonemizer.UNICODE))
parts_of("ab [[xy]] cd") == ["ab ", Phonemes("xy"), " cd"]  # True
codepoints.phonemize(["ab ", Phonemes(["oʊ", "k"])])  # [['a', 'b', ' ', 'oʊ', 'k']]
codepoints.prepare(["ab ", Phonemes("xy")]) == ["ab ", Phonemes("xy")]  # True
```

## Configuration

`FrontendConfig` holds what does not change from call to call:

| Field | Default | Meaning |
| --- | --- | --- |
| `lang` | Required | The language of the voice |
| `phonemizer` | `None` | The backend. `None` takes the default backend for `phonemizer_lang`, else for `lang` |
| `alphabet` | `Alphabet.IPA` | The output alphabet of the backend |
| `model` | `None` | The model of a model-backed backend |
| `stages` | `Stages()` | The stage settings of the frontend |
| `normalizer` | `None` | A `(text, lang) -> str` hook. `None` means no normalisation |
| `corrections` | `None` | The `Corrections` of what the engine misreads. `None` means the engine's own phonemes |
| `phonemizer_lang` | `None` | The language the backend reads, when it is not `lang`. The normaliser, the diacritizer and casing read `lang` |
| `keep_punctuation` | `False` | Keep clause punctuation, as the voice was trained |
| `strict` | `False` | Raise on a failure, instead of a warning |
| `whole_text_limit` | `WHOLE_TEXT_LIMIT` | Above this many characters, a whole-text backend reads each paragraph alone. `None` turns the cut off |

`TextFrontend(config, backend=None)` builds the backend from the
configuration. Give `backend=` an instance to use that instance. The backend
reads with the `keep_punctuation` and the `strict` of the configuration. When
the instance has other values, the frontend uses a shallow copy with the
configured values, and the instance that you gave does not change.

A voice trained with an espeak voice that is not its text language sets
`phonemizer_lang`. A Twi voice trained with the espeak voice `lfn` uses
`FrontendConfig("tw", phonemizer_lang="lfn", phonemizer=Phonemizer.ESPEAK)`:
Twi text is normalised as Twi and phonemized as `lfn`. A call whose
`Stages.lang` is not `lang`, such as a cloning reference, phonemizes in its
own language. The comparison ignores case and reads `_` as `-`, so `en-us`
and `en_US` are the language `en-US`.

When the backend has a `get_lang` method, the frontend calls it once, so an
unsupported language fails when the frontend is built. The Grapheme and
Unicode backends take any language, and they have no `get_lang`.

## Stages for one call

`Stages` holds the stage settings. The configuration holds the settings of the
frontend, and each call can give its own:

| Field | Default | Meaning |
| --- | --- | --- |
| `normalize` | `None` | `False` skips the normalisation hook. `None` runs it, unless the frontend sets `False` |
| `diacritize` | `None` | `True` or `False` adds or skips the diacritizer |
| `diacritizer_model` | `None` | The model of the diacritizer |
| `lang` | `None` | The language of the text, for example a cloning reference |
| `casing` | `None` | A `str -> str` function. Training sets one. A backend that owns `normalize` gets none |
| `chunk` | `None` | The chunk size, a `Chunk` or its value. `None` takes `Chunk.SENTENCE` |

A value that the call sets wins. A value of `None` takes the value of the
frontend. A `lang` that neither sets is the language of the configuration.

When neither sets `diacritize`, Arabic diacritizes and other languages do not.
Arabic means `ar` with any region, and each Arabic language in Arabic script,
such as `arz` and `apc`. linguatag measures these at a distance of 5 or less
from `ar`.

The graphemes frontend of the chunk example shows what the diacritizer adds.
With `diacritize=True`, bifonia writes the closed vowel of *sêde* (thirst):

```python
frontend.phonemize("Tenho sede.", Stages(diacritize=True))   # [['t', 'e', 'n', 'h', 'o', ' ', 's', 'ê', 'd', 'e', '.']]
frontend.phonemize("hello", Stages(lang="en-GB", diacritize=False))  # [['h', 'e', 'l', 'l', 'o']]
```

`diacritize=False` means that the frontend adds no diacritizer. A backend that
owns the stage still runs it, because it needs the marks to read the text.

## Methods

| Method | Returns | Use |
| --- | --- | --- |
| `phonemize_lazy(text, stages=None)` | An iterator of phoneme lists, one per chunk | Synthesis. The first chunk is ready before the next one is read, or one clause later where [unread runs](#unread-runs) say so |
| `phonemize(text, stages=None)` | A list of phoneme lists, one per chunk | The same, all at once |
| `phonemize_flat(text, stages=None)` | One phoneme list | Training. The sentence chunks of `phonemize`, joined by the rule of the clause tokens |
| `segments(text, stages=None, join_sentences=False)` | An iterator of `Segment`, one per chunk | The chunks with the side streams of a whole-text backend, in step with the symbols |
| `say_as(text, interpret_as, format=None, detail=None, lang=None)` | A string | The text in the form that an SSML `say-as` element names, read by the normalisation hook. The hook runs also for a backend that owns `normalize`. With no hook, or without the `normalize` extra, the text comes back as written, with one warning |
| `prepare(text, stages=None)` | The text after the stages | An engine that reads text and not phonemes. The whitespace at the edges of each piece of text between blocks stays |
| `identity()` | A `PhonemizerIdentity` | What phonemizes the language of the frontend, with `frontend` set to `FRONTEND_VERSION` |
| `with_backend(backend)` | A new `TextFrontend` | The same configuration with another backend instance |
| `register(graph)` | `None` | Adds a `text -> <alphabet>` edge to a `ConversionGraph` |

A chunk that gives no phonemes is not in the output. A block adds its symbols
to the sentence before it, and the text after a block starts a new sentence. A
closing mark after a block, right after it or after whitespace, goes with the
block, so no chunk starts with a mark that closes a block's sentence. A quote
that opens the next word, and a symbol that the backend reads as a word, such
as dizione's `%`, are not such marks. Neither is a quote, an apostrophe,
`¡`, `¿` or an ellipsis after whitespace that follows the marks, with a word
after it, nor a mark that comes after such a quote. A block before the first text is a chunk of its own at
`sentence` and `clause` size, and it starts the chunk after it at `paragraph`
and `none` size. A space next to a block in the text becomes a space symbol:

```python
frontend = TextFrontend(FrontendConfig("en", Phonemizer.UNICODE))
frontend.phonemize("ab [[xy]] cd")
# [['a', 'b', ' ', 'x', 'y', ' '], ['c', 'd']]
```

The edge that `register` adds gives the result of `phonemize_lazy`, not a
string, so it ends a route. A `stages=` key in the routing context goes to the
call:

```python
from scriptconv.graph import ConversionGraph

graph = ConversionGraph()
frontend.register(graph)
list(graph.convert("ab. cd.", "text", "ipa", stages=Stages(normalize=False)))
# [['a', 'b'], ['c', 'd']]
```

## Corrections

An engine can misread a word, a homograph or a liaison. A backend gives the
phonemes of its engine and corrects none of them, because a voice learned
those phonemes. `corrections=` puts the corrections around the backend. The
step is off by default, and the caller sets it. `respell` spells the text so
that the engine reads it right, and `correct` changes the phonemes after, for
what no spelling can fix:

```python
from scriptconv.frontend import Corrections

close = Corrections(respell=lambda text, voice: text.replace("close the", "cloze the"))
corrected = TextFrontend(FrontendConfig("en", Phonemizer.GRAPHEMES, corrections=close))
["".join(chunk) for chunk in corrected.phonemize("Please close the door. It is close.")]
# ['please cloze the door', 'it is close']
[segment.text for segment in corrected.segments("Please close the door.")]
# ['Please close the door.']
```

Each function takes the name that the backend gives to the language, such as
`en-us`, as its last argument. `correct` gets every symbol of the segment, also
the space after a mark at its end. The text of a segment and `prepare` keep the
text as the caller wrote it, because only the engine reads the respelling. A
failed function follows the failure policy of the stages.

`espeak_corrections()` returns the corrections for the espeak backend. They
need `scriptconv-copyleft`, because their word lists have a copyleft licence.
Use them for the training text of a voice and for its inference, or for its
inference alone: they keep to the phonemes that espeak-ng writes. A backend
that reads whole text, or that runs text stages inside its engine, takes no
corrections, and the constructor raises `ValueError`: the frontend never sees
the text that such an engine reads. The `corrections` field of `identity()`
tells whether a frontend corrects, also when its `revision` is `None`.

## Normalisation

scriptconv does not normalise text. It reads its input as normalised text. The
hook is off by default, and the caller sets it. `spoken_normalizer()` returns
`text2spoken.normalize` for the hook. It needs the `normalize` extra:

```python
from scriptconv.frontend import spoken_normalizer

frontend = TextFrontend(FrontendConfig("en", Phonemizer.UNICODE,
                                       normalizer=spoken_normalizer()))
frontend.phonemize("I have 5 cats.")
# [['I', ' ', 'h', 'a', 'v', 'e', ' ', 'f', 'i', 'v', 'e', ' ', 'c', 'a', 't', 's']]
```

The normalise and diacritize stages run in one of three places:

- **The frontend runs the stage.** This is the default. The backend reads the
  text that the stage gives.
- **The backend owns the stage.** The backend names the stage in
  `owned_stages`. The frontend does not run the stage, and it gives nothing to
  the backend. The backend runs its own code for the stage.
- **The backend accepts the stage as a hook.** The backend names the stage in
  `accepted_hooks`. The frontend does not run the stage on the text. It gives
  the backend a callable that takes one text and runs the stage in the
  language and the stages of the call. The backend calls it where its engine
  reads text. The diacritize callable adds only combining marks: it keeps the
  letters of its input, also when the diacritizer changes a letter.

The orthography2ipa backend accepts `normalize` and `diacritize`. It gives the
normaliser to its engine as `expand` and the diacritizer as `mark`. The engine
runs `expand` on each plain run of text, but not on a `<phoneme>` tag or a
forced word. The normaliser callable keeps the whitespace at the edges of the
run.

## Say-as and strict mode

`say_as(text, interpret_as, format=None, detail=None, lang=None)` reads one run
of text in the form that an SSML `say-as` element names. It sends the text
through the normalisation hook, with the attributes as the keyword
`say_as=text2spoken.SayAs(...)`. The hook runs also when the backend owns the
`normalize` stage.

```python
from scriptconv.frontend import spoken_normalizer

says = TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, normalizer=spoken_normalizer()))
says.say_as("123", "ordinal")                   # 'one hundred twenty-third'
says.say_as("123", "cardinal")                  # 'one hundred twenty-three'
says.say_as("3", "ordinal", lang="pt-PT")       # 'terceiro'
```

The hook decides what a call gives. Three cases exist:

| Hook | What `say_as` gives |
| --- | --- |
| The hook of `spoken_normalizer()`, or any hook that takes the `say_as` keyword | The text in the form that the attributes name |
| A hook with no `say_as` keyword | The text as written, with the warning `normalize failed` in `strict=False`, and `StageError` in `strict=True` |
| No hook, or no `normalize` extra | The text as written, with one warning that names the extra, in every mode |

```python
from scriptconv.phonemizers import StageError


def upper(text, lang):
    return text.upper()

TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, normalizer=upper)).say_as("123", "ordinal")   # '123'
TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES)).say_as("123", "ordinal")                    # '123'
TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, normalizer=upper, strict=True)).say_as("123", "ordinal")   # StageError: normalize failed for lang='en-US'
```

The `strict` flag of the frontend does not make text2spoken strict. It only
decides what the frontend does when the hook raises. text2spoken has its own
flag, `NormalizationParams(strict=True)`, which the caller binds to the hook. A
value that text2spoken does not read, such as `address` for `de-DE`, gives the
plain reading with a `ParameterNotHonouredWarning`, unless the hook binds that
flag:

| Hook | `strict` of the frontend | `say_as("Hauptstr. 12", "address")` for `de-DE` |
| --- | --- | --- |
| `spoken_normalizer()` | `False` or `True` | `'Hauptstr. zwölf'`, with `ParameterNotHonouredWarning` |
| `functools.partial(normalize, params=NormalizationParams(strict=True))` | `False` | `'Hauptstr. 12'`, with `normalize failed` logged |
| The same | `True` | `StageError`, chained to `UnsupportedParameterError` |

```python
import functools
from text2spoken import NormalizationParams, normalize

hook = functools.partial(normalize, params=NormalizationParams(strict=True))
lax = TextFrontend(FrontendConfig("de-DE", Phonemizer.GRAPHEMES, normalizer=hook))
strict = TextFrontend(FrontendConfig("de-DE", Phonemizer.GRAPHEMES, normalizer=hook, strict=True))
lax.say_as("Hauptstr. 12", "address")           # 'Hauptstr. 12'
strict.say_as("Hauptstr. 12", "address")        # StageError: normalize failed for lang='de-DE'
```

## Unread runs

An unread run is a stretch of text that reaches the listener as nothing or as
raw characters. `segments()` gives the runs of each chunk in `Segment.unread`,
in text order. Each run is an `UnreadRun` with `text`, `start`, `end` and
`reason`. The offsets index `Segment.text`, so `segment.text[run.start:run.end]`
is `run.text`. Two sources report runs:

- **The normaliser.** The `reason` is `"normalizer"`. It covers a form that
  `spoken_normalizer()` leaves as written, such as `1,5` in Kabyle. A text with
  no digit and none of ``% $ € £ ¥ ° ² ³ ½ + = < > @ # & / §`` makes no call.
- **The backend.** The `reason` is `"backend"`. The orthography2ipa backend
  reports each digit run. It also reports each run of letters in a script other
  than the script of the language, when the engine gives no symbol for the run.
  With a `normalize` hook it reports no digit. The dizione backend reports each
  run of letters outside the Latin script.

A stretch that both sources report appears once, with the reason
`"normalizer"`. Every other backend reports nothing, because its engine gives
no signal. A block `[[...]]` is never scanned.

```python
kab = TextFrontend(FrontendConfig("kab-DZ", Phonemizer.GRAPHEMES, normalizer=spoken_normalizer()))
[(run.text, run.start, run.end, run.reason)
 for segment in kab.segments("yuɣ 1,5 n tmellalin") for run in segment.unread]   # [('1,5', 4, 7, 'normalizer')]
```

A backend that reads whole text, such as dizione, gives `Segment.text` as
`None`. Then `start` and `end` index the staged text of the cut that the run
came from, and only `run.text` identifies the run. A joined chunk holds the
runs of all its cuts, in order.

A run goes with the text of a chunk that has phonemes. A clause that gives no
phonemes passes its runs to the next clause of its sentence, or to the last
one, and its text joins the text of that clause. A text that gives no segment
at all, such as `12.` for an engine that drops digits, gives no run in
non-strict mode.

The orthography2ipa backend reports runs, so it gives a clause chunk after it
reads the next clause of the same sentence. A backend that reads whole text,
such as dizione, reads the text before its first chunk at every size. The frontend
with `spoken_normalizer()` does the same when a later clause of the sentence
holds a digit or one of the symbols above. The wait stops at the end of the
sentence. Every
other configuration gives each chunk before it reads the next one.

With `strict=True`, a chunk with a run raises `UnreadTextError`. Its `unread`
attribute holds the texts of the runs. With `strict=False`, the call raises
nothing and logs nothing. `prepare` and `say_as` raise nothing for a run in
strict mode. At the clause size, a clause that waits is not given when the
next clause of its sentence raises.

```python
from scriptconv.phonemizers import UnreadTextError

strict = TextFrontend(FrontendConfig("en-US", Phonemizer.ORTHOGRAPHY2IPA, strict=True))
strict.phonemize("I have 15 apples")            # UnreadTextError: unread text ['15'] (lang='en-US')
```

## Failures

| Case | `strict=False` | `strict=True` |
| --- | --- | --- |
| A stage raises | A warning. The text continues without that stage | `StageError`, with the stage error as its cause |
| A diacritizer extra is missing | A warning at each call. The text continues without diacritics | `ImportError` when the frontend is built. The message names the extra |
| A sentence with letters or digits gives no phonemes | A warning | `UnreadTextError`. Its `unread` attribute holds the sentence |
| A chunk holds an [unread run](#unread-runs) | The run is in `Segment.unread` | `UnreadTextError`. Its `unread` attribute holds the texts of the runs |
| The backend does not support the language | `UnsupportedLanguageError` when the frontend is built | The same |

The warnings go to the `scriptconv.frontend` logger. A base install has no
diacritizer, and Arabic diacritizes by default, so an Arabic frontend without
the `tashkeel` extra warns and reads the text without diacritics.

## The module function

`scriptconv.phonemizers.phonemize(text, lang)` does not use `TextFrontend`. The
backend reads the whole text with `phonemize_string` and returns one string. No
stage runs, the text is not split into sentences, and an inline block reaches
the backend as text.

The result can differ from the phonemes of a frontend for the same text: the
frontend splits sentences and blocks, and it can diacritize and normalise.
Build a `TextFrontend` to get the phonemes that a voice reads.

`identity()` of a frontend carries `FRONTEND_VERSION`, the version of the
stage order. A change to the steps raises it, so a dataset phonemized under
older steps is detectable. A backend called directly has `frontend=None`.

The `revision` of a frontend is the `revision` of its backend, then one
`;name==version` for each stage library that the frontend runs:

- `text2spoken` when the normaliser is `spoken_normalizer()` and normalisation
  is on. The frontend adds each distribution in
  `text2spoken.distributions(lang)`, in that order: text2spoken itself, then
  the libraries that write the spoken words, for example numtag and
  chronologia. A release of one of them changes the revision.
  A backend that owns `normalize` adds nothing.
- the diacritizer distribution of the language, when the frontend diacritizes
  with the default model: `text2tashkeel` for Arabic, `stressonnx` for the
  stress languages, `bifonia` for European Portuguese and `phonikud-onnx` for
  Hebrew. A backend that owns `diacritize` adds nothing.
- the `revision` of the corrections, when the configuration sets any.

```text
scriptconv==X;text2tashkeel==Y
scriptconv==X;text2spoken==A;linguatag==B;quebra-frases==C;unicode-rbnf==D;numtag==E;chronologia==F
```

The `revision` is `None` when scriptconv cannot vouch for a stage, so a
`version` difference shows. These cases give `None`:

- the backend has no `revision`
- the normaliser is another callable, or text2spoken is not installed
- the frontend diacritizes with a model that the stages name
- the diacritizer is not installed
- a casing runs

`identity()` reads installed versions only. After the engine imports, a call
takes from under a millisecond to a few tens of milliseconds; the first call
can take longer, because it resolves the language through the engine.

---
[← Prev](identity.md) · [Home](index.md) · [Next →](ovos.md)
