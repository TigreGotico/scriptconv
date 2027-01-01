# Run without a network, and fetch the models first

<!-- agent-hint
covers: which backends and stages download a model, where each file goes, how to fetch it before a run offline, and what each one raises when no copy exists
source: scriptconv/diacritics.py (_default_phonikud_model, _nakdimon_model), scriptconv/phonemizers/g2pw.py (_hub_file), leokani.py, nemo_ipa.py, lir.py, en.py, mul.py
generated: no
verify: python scripts/check_doc_page.py docs/offline.md
see: docs/backends.md, docs/diacritics.md, docs/troubleshooting.md
-->

Most backends ship their data and need no network. Some fetch a model on first
use, and a few need a file that the caller supplies. This page lists them,
tells how to fetch the files while a network is up, and shows what happens
when a file is missing and the network is off.

## Example

An install with an empty Hugging Face cache and `HF_HUB_OFFLINE=1` fails at the
construction of a model backend, with `ModelUnavailableError`:

```bash
HF_HOME=$(mktemp -d) HF_HUB_OFFLINE=1 python -c "
from scriptconv.phonemizers import Phonemizer, get_phonemizer
get_phonemizer(Phonemizer.KOLOKWA)"
```

```text
scriptconv.phonemizers.errors.ModelUnavailableError: TigreGotico/kolokwa-g2p-onnx/model.onnx at revision 3729a707e532ba2929c884288bacf5d5d76f7316 is not in the Hugging Face cache with sha256 bf93add9810693828f06485a7f898964bfeb6734e7474935525504a54555b81a and cannot be downloaded: An error happened while trying to locate the file on the Hub and we cannot find the requested files in the local cache. Please check your connection and try again or make sure your Internet connection is on.
```

The same command with the cache filled gives a working backend. The
constructor of each model backend fetches its files, so building the backend
once with a network is the whole fetch step:

```python
from scriptconv.phonemizers import FrontendError, ModelUnavailableError

issubclass(ModelUnavailableError, FrontendError)   # True
issubclass(ModelUnavailableError, ValueError)      # True
```

## Steps

1. Find the backend or the stage in the table below.
2. While the network is up, run the fetch step of its row once. For a backend
   it is `get_phonemizer(Phonemizer.<NAME>)`. For a diacritizer it is one call
   of `diacritize(text, lang)`.
3. Set `HF_HUB_OFFLINE=1` for the files of the Hugging Face cache. The Hub
   client then reads only its cache. The other rows have no switch: they read
   their cache directory, and fail when it holds no file.
4. Copy the cache directories to the offline machine, or set the same
   environment variables there.

## What each row needs

| Backend or stage | Fetched from | Stored in | With no copy | Basis |
| --- | --- | --- | --- | --- |
| `diacritize` for Hebrew, phonikud | The phonikud ONNX file on Hugging Face, by `urllib.request` | `<base>/scriptconv/phonikud` | `urllib.error.URLError` | run |
| `diacritize` for Hebrew, `diacritizer_model="nakdimon"` | The Nakdimon ONNX file at a fixed commit, with a pinned sha256 | `<base>/scriptconv/nakdimon` | `ModelUnavailableError` that names the file and the cause | run |
| `diacritize` for Arabic | Nothing for the default model, which ships in the text2tashkeel wheel. Another model: text2tashkeel | The Hugging Face cache | The error of text2tashkeel | code |
| `diacritize` for a stress language | stressonnx, `TigreGotico/stressonnx-models` at a pinned revision | The Hugging Face cache | The error of stressonnx | code |
| `g2pw` | `rhasspy/piper-checkpoints` and `google-bert/bert-base-chinese` at pinned revisions, each file with a pinned sha256 | The Hugging Face cache | `ModelUnavailableError` | code |
| `leokani` | `milliwattlabs/leokani-g2p` at a pinned revision, each file with a pinned sha256 | The Hugging Face cache | `ModelUnavailableError` | code |
| `nemo_ipa` | `Phoonnx/magpietts-multi-357m-unicode` at a pinned revision, each file with a pinned sha256 | The Hugging Face cache | `ModelUnavailableError` | code |
| `kolokwa` | `TigreGotico/kolokwa-g2p-onnx` at a pinned revision, each file with a pinned sha256 | The Hugging Face cache | `ModelUnavailableError` | run |
| `deepphonemizer` | A checkpoint of `DeepPhonemizer.MODELS`, by `requests` | `~/.local/share/deepphonemizer` | The error of `requests` | code |
| `g2pen` | Nothing: the NLTK data of `python -m nltk.downloader averaged_perceptron_tagger cmudict` | The NLTK data directory | `ModelUnavailableError` that names the missing resources | code |
| `byt5`, `charsiu`, `phonetisaurus` | Nothing: pass `model=<path>`. scriptconv never downloads these | The path that you give | `ValueError` when no path is given | code |
| `dizione`, `openjtalk`, `matoub_kab`, `graphemes`, `unicode` | Nothing: the data ships in the wheel or in the engine package | The installed package | Not applicable | code |

The last column tells how the row was checked. A row marked `run` comes from a
run with an empty cache and no network. A row marked `code` comes from reading
the code, and no run of it was made.

`<base>` is `$SCRIPTCONV_CACHE` when it is set, else `$XDG_CACHE_HOME`, else
`~/.cache`. The Hugging Face cache is the directory that `HF_HOME` names, and
`~/.cache/huggingface` when it is unset. Some engine packages download data
of their own, for example the pygoruut executable and the openphonemizer
checkpoint. Their own documentation names those files.

## How the checks work

The files of the Hugging Face cache each have a pinned revision and a pinned
sha256. A cached file with another sha256 is downloaded again once, unless the
Hub is offline (`HF_HUB_OFFLINE`). With no copy that passes the check, the
backend raises `ModelUnavailableError`.

The Nakdimon file must have its pinned sha256 when it is downloaded and each
time it loads from the cache. A cached file that fails the check or does not
load is removed and downloaded again once.

The phonikud file has no sha256 check. The download goes to a temporary file
that replaces the cache file only when it is complete, so a failed download
leaves no partial file.

To skip a download, give a local file where the code accepts one. For
Hebrew, pass `phonikud_model=` a path or a zero-argument callable that
returns a path, to use another model, for example on a host with no network.
The page
[backends.md](backends.md#model-files) lists those arguments for each backend.

---
[← Prev](languages.md) · [Home](index.md) · [Next →](performance.md)
