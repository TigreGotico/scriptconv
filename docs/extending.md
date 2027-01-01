# Add a backend

<!-- agent-hint
covers: how to run your own phonemizer inside TextFrontend, the steps to add a backend to the registry, and the differential harness
source: BasePhonemizer in scriptconv/phonemizers/base.py, scriptconv/phonemizers/enums.py and registry.py, scripts/backend_table.py, scripts/differential, tests/test_phonemizers_base.py
generated: no
verify: python scripts/check_doc_page.py docs/extending.md
see: docs/phonemizers.md, docs/backends.md, docs/frontend.md
-->

This page shows how to use a phonemizer of your own with `TextFrontend`, and
how to add a backend to the registry so that a voice configuration can name
it.

## Run your own backend

A backend is a subclass of `BasePhonemizer` with one method,
`phonemize_string(text, lang)`. It returns the phonemes of one sentence as a
string. This backend keeps the vowels:

```python
from scriptconv.phonemizers import Alphabet, BasePhonemizer


class Vowels(BasePhonemizer):
    def phonemize_string(self, text, lang):
        return "".join(char for char in text.lower() if char in "aeiou ")


backend = Vowels(Alphabet.UNICODE)
backend.phonemize_to_list("Hello", "en")        # ['e', 'o']
backend.phonemize("Hello. Bye", "en")           # [['e', 'o'], ['e']]
```

The base class cuts the text into sentences and calls `phonemize_string` on
each one. Hand the instance to a `TextFrontend` to get the stage order, the
chunk sizes and inline phoneme blocks:

```python
from scriptconv.frontend import FrontendConfig, TextFrontend

frontend = TextFrontend(FrontendConfig("en", alphabet=Alphabet.UNICODE), backend=backend)
frontend.phonemize("Hello world. Good day.")
# [['e', 'o', ' ', 'o'], ['o', 'o', ' ', 'a']]
"".join(frontend.phonemize_flat("Hello world. Good day."))   # 'eo o oo a'
```

The frontend asks a backend that has a `get_lang` method whether it supports
the language, and a backend without one takes any language.
[phonemizers.md](phonemizers.md#the-contract) lists the rest of the contract:
`owned_stages`, `reads_whole_text`, `engine_distribution` and the revision.

A backend that knows which stretches of text its engine drops overrides
`unread(text, lang)`. It returns a tuple of `UnreadRun` with the reason
`"backend"`, and `segments()` passes them on in `Segment.unread`. The base
method returns `()`, because most engines give no signal.

## Add the backend to the registry

A backend in the registry has a name that a voice configuration stores. These
steps add one to scriptconv:

1. Add a member to `Phonemizer` in `scriptconv/phonemizers/enums.py`. The
   value is wire format, so choose it once.
2. Add a row to `_BACKENDS` in `scriptconv/phonemizers/registry.py`: the
   member, the module, the class name, the package, the extra and the first
   release that holds the member. `PHONEMIZER_REGISTRY` and
   `PHONEMIZER_SINCE` come from the rows. The class imports on first use, so
   the module may import the engine at the top.
3. Add the extra to `pyproject.toml`, and a row for it to the Extras table of
   the README. An extra groups backends by purpose, so a backend that fits an
   existing extra joins it.
4. Put the wrapper in scriptconv-copyleft or scriptconv-nonfree when the
   engine is under a copyleft or a non-commercial licence, and give the
   registry row `COPYLEFT` or `NONFREE` as its package.
5. Run `python scripts/backend_table.py --write` to add the row to
   [backends.md](backends.md#the-table).
6. Update the member count in `tests/test_phonemizers_base.py`, and add tests
   for the wrapper.
7. Write the golden of the [differential harness](#differential-harness)
   again, because it records the registry rows.

Run the suite and the checks of `AGENTS.md` before you push. The registry then
resolves the name of your backend:

```python
from scriptconv.phonemizers import Phonemizer, get_phonemizer_class

get_phonemizer_class(Phonemizer.UNICODE).__name__   # 'UnicodeCodepointPhonemizer'
```

## Differential harness

`scripts/differential` shows whether two versions of the code give the same
output. It reads the lines of `tests/differential/corpus.tsv` through
`TextFrontend` with each backend, and it records the segments, the unread runs,
the identity and the errors. It also records these:

- every key of the notation tables through its converter
- the notation converters, the text functions, the script functions, the
  conventions and `strip_diacritics`
- calls that the corpus does not make, such as per-call `Stages`, direct backend
  calls and the identity of stub backends
- the rows of `PHONEMIZER_REGISTRY` and the versions of `PHONEMIZER_SINCE`

The pinned backends are `graphemes`, `unicode` and the stubs of the harness. The
harness replaces quebra-frases, text2tashkeel, text2spoken and the installed
versions with stand-ins for them. Their output depends on scriptconv and
linguatag only, and `tests/differential/golden.jsonl` holds it.
`tests/test_differential.py` compares a new record with the golden. The
environment backends, such as orthography2ipa and epitran, depend on the
installed engines and have no golden.

The harness gives the frontend no real text2spoken normaliser and no real
text2tashkeel diacritizer. The environment backends get `diacritize=False` and
no normaliser.

To compare two trees, record each one in the same environment and compare the
two files. `--tree` names the tree. Without `--tree`, `record` reads the
repository of the harness. It stops when Python imports another copy of
scriptconv. Without `--pinned`, the record holds the environment backends also.
`--backends` names the backends to record.

An environment backend whose engine is older than the floor of `pyproject.toml`
records an error in place of its output. The two records are then equal and
prove nothing for that backend, so install the floors before the two records.

```bash
python scripts/differential record --tree ../other-tree --out before.jsonl
python scripts/differential record --out after.jsonl
python scripts/differential compare before.jsonl after.jsonl
```

Write the golden again only in a pull request that changes output on purpose.
The diff of the golden then shows the change:

```bash
python scripts/differential record --pinned --out tests/differential/golden.jsonl
```

Add a corpus line at the end of the file, because a record is keyed by its line
number.

`tests/differential/symbols.json` holds the keys of the notation tables and of
the script labels, and `tests/test_differential.py` fails when it does not
agree with the tree. Write it again, and then record the golden again:

```bash
python scripts/differential symbols --out tests/differential/symbols.json
```

The command sees each module-level mapping, set, list and tuple of
`scriptconv.notation` and of each module in it, and `_LABEL_MAP` of
`scripts.py`. A collection that is no table of symbols has its reason in
`_NOT_TABLES` of `symbols.py`. The command does not see a table inside a function or a class, a table written as a string or a
regular expression, or a table of another module.

The command does not write the file when a table of the committed
`symbols.json` is gone from the tree. This occurs when a table moves or changes
its name. Do not write the file again. Point `scripts/differential/symbols.py`
at the new place of the table, under the same key. When a table is deleted on
purpose, name it with `--drop`:

```bash
python scripts/differential symbols --drop _TABLE --out tests/differential/symbols.json
```

---
[← Prev](sentence-gate.md) · [Home](index.md) · [Next →](cli.md)
