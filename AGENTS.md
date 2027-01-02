# AGENTS.md

scriptconv detects the writing system of a text, converts between scripts and
phoneme notations, and phonemizes text through one registry of backends. The
core has no dependencies, and each phonemizer engine sits behind an extra.

## Map

| Path | Holds |
|---|---|
| `scriptconv/scripts.py`, `notation/`, `translit.py`, `cangjie.py`, `readings.py`, `conventions.py`, `graph.py` | The core modules, one docs page each |
| `scriptconv/diacritics.py` | `diacritize` and `strip_diacritics`, and the diacritics graph edges |
| `scriptconv/spellings.py` | `Spellings`, the text step that replaces words with their spellings ([docs/spellings.md](docs/spellings.md)) |
| `scriptconv/frontend.py` | `TextFrontend`, the stage order for a voice |
| `scriptconv/parts.py` | `Phonemes` and `parts_of`: a text as parts of written text and phoneme symbols |
| `scriptconv/corrections.py` | `Corrections`, what a caller corrects around an engine |
| `scriptconv/phonemizers/base.py` | `BasePhonemizer`, the contract of a backend |
| `scriptconv/phonemizers/builtin.py` | `GraphemePhonemizer` and `UnicodeCodepointPhonemizer` |
| `scriptconv/phonemizers/mul/` | The multilingual backends, one module for each engine: `byt5.py`, `charsiu.py`, `gruut.py`, `goruut.py`, `epitran.py`, `phonetisaurus.py`; `session.py` holds `make_session` |
| `scriptconv/phonemizers/errors.py`, `segments.py`, `identity.py` | The errors, `Segment` and `UnreadRun`, and `PhonemizerIdentity` |
| `scriptconv/phonemizers/marks.py` | The clause marks: `split_clauses`, `join_sentences` and the chunk types |
| `scriptconv/phonemizers/engines.py` | `require_engine`, the import of an optional engine |
| `scriptconv/phonemizers/enums.py` | The `Phonemizer` and `Alphabet` enums |
| `scriptconv/phonemizers/registry.py` | `PHONEMIZER_REGISTRY`, `LANG_DEFAULTS`, `get_phonemizer` |
| `scriptconv/phonemizers/f5tts/` | The F5-TTS backends and their copied engine |
| `scriptconv/phonemizers/zh_num/` | The copied Chinese number rules that `zh.py` uses |
| `scriptconv/phonemizers/_thirdparty/`, `_vendored/` | Copied engines, each named in `NOTICE` |
| `scripts/` | The differential harness `differential/` ([docs/extending.md](docs/extending.md#differential-harness)), the licence check, the backend table generator, the docs page check, the figure generator `docs_figures.py` and measurement scripts |
| `examples/` | Runnable examples, run by `tests/test_examples.py` |
| `docs/` | The documentation. [docs/index.md](docs/index.md) gives the reading order |

## A copied engine

`NOTICE` names each copied unit and its paths. `tests/test_wheel_licences.py`
reads its licence table from `NOTICE`. The copied engines of the package are
in `scriptconv/phonemizers/_thirdparty/` and `_vendored/`, or in a package of
their own with this layout. A new copied engine has this layout, and a unit
that moves out of those two folders takes it:

- The engine is a package `scriptconv/phonemizers/<engine>/`.
- When the public module is named for the engine
  (`scriptconv.phonemizers.f5tts`), the wrapper is `__init__.py` of the
  package, so each class keeps the path
  `scriptconv.phonemizers.<engine>.<Class>`.
- When the public module has another name (`ru.py` for `vosk_g2p`), it stays
  where it is. The package holds the copied files, the licence and
  `UPSTREAM.md`. Its `__init__.py` holds a docstring and nothing else.
- The copied files are under the package. Do not edit them.
- The old path under `_thirdparty/` or `_vendored/` stays importable through one
  line until no package imports it.
- `tests/test_wheel_licences.py` lists the engine folder in `VENDORED`, and each
  Python file of ours in it in `FIRST_PARTY`.
- `UPSTREAM.md` in the package states the project, the URL, the commit, the
  licence and each local change.
- When the `Path` of a unit is a whole package folder and the unit has no
  notice file, each file of the folder, the wrapper included, names the
  licence.

## Setup and tests

```bash
uv venv
uv pip install --prerelease=allow -e '.[test]'
pytest tests/
```

CI runs the same suite on Python 3.11, 3.12 and 3.13 with `espeak-ng`
installed (`.github/workflows/build-tests.yml`).

## Rules that the code, the tests or the docs enforce

- The core imports no third-party module. `tests/test_core_imports.py` fails
  otherwise, and `pyproject.toml` keeps `dependencies = []`.
- A `Phonemizer` value is wire format, because voice configs store it. Never
  rename one. See [docs/phonemizers.md](docs/phonemizers.md).
- A backend imports its engine lazily. A missing engine raises an
  `ImportError` that names the extra
  (`tests/test_phonemizers_friendly_import_errors.py`).
- [docs/backends.md](docs/backends.md) holds one row per `Phonemizer`
  member, in enum order, and each member is named on one `docs/backends-*.md`
  page. `python scripts/backend_table.py --write` writes the rows, and
  `tests/test_backend_table.py` fails on a stale table.
- `docs/img/*.png` and the Mermaid diagram of `docs/graph.md` come from the registry,
  the graph, `scripts/time_owner_backends.txt` and `benchmarks/results/frontend.json`.
  `scripts/docs_figures.py --check` fails otherwise.
- The python examples of each page with an agent hint give the results that
  the page shows. `tests/test_doc_pages.py` fails otherwise.
- No extra installs a copyleft or non-commercial distribution, except those
  that `scripts/check_extra_licences.py` lists. Such a wrapper goes to
  scriptconv-copyleft or scriptconv-nonfree. `tests/test_wheel_licences.py`
  checks the wheel. See [docs/install.md](docs/install.md).
- scriptconv does not normalise text. Normalisation is the caller's hook. See
  [docs/stack.md](docs/stack.md).
- A text step is code of this repo and not of phoonnx. A text step takes
  text and gives text, and needs no voice and no audio. Examples are a
  sentence split, a rule for a line break and a repair of quotes. The spoken
  form of a number or a date stays in the normalisation hook.
- ByT5, Charsiu and phonetisaurus never download a model. See
  [docs/backends.md](docs/backends.md#model-files).
- A backend reports a `revision` that lists the versions of the distributions
  that give its phonemes, and it never hashes code. See
  [docs/identity.md](docs/identity.md).

## Before a push

```bash
pytest tests/
python scripts/check_extra_licences.py
python scripts/backend_table.py --check
python scripts/docs_figures.py --check          # the PNG figures and the graph diagram
python scripts/bench_frontend.py --check        # the timing tables of docs/performance.md
python scripts/check_doc_page.py docs/stack.md   # once for each changed page
```

After a change to the code or to a page, run the `verify` command in the
agent hint of each page that the change touches. The hint is the HTML comment
under the title of the page. `scripts/check_doc_page.py` runs the examples of a
page, and its docstring lists what it checks. `tests/test_doc_pages.py` runs
it on each page that has a hint.

The build workflow runs on pull requests to `dev` and `master`. The two licence
workflows run on pull requests to `dev`.
