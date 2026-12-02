# Performance

<!-- agent-hint
covers: what a first call and a warm call cost, how time grows with text length, how the first list of a lazy read arrives, the timing of the backends that read whole text, and how to measure
source: scripts/bench_frontend.py and benchmarks/results/frontend.json, scripts/time_owner_backends.py and scripts/time_owner_backends.txt, WHOLE_TEXT_LIMIT in scriptconv/frontend.py, docs/img/plot_frontend_length.py, docs/img/plot_owner_backend_timing.py
generated: yes for the tables between the bench markers, by scripts/bench_frontend.py, and for the figures of docs/img, by the plot scripts. Edit the script, not the output
verify: python scripts/docs_figures.py --check && python scripts/bench_frontend.py --check && python scripts/check_doc_page.py docs/performance.md
see: docs/frontend.md, docs/backends.md
-->

This page shows what a phonemizer call costs, how the cost grows with the
length of the text, and how to measure it on your own machine. The first-call,
warm-call and length numbers come from `scripts/bench_frontend.py`, which
writes `benchmarks/results/frontend.json`. The whole-text numbers come from two
runs of `scripts/time_owner_backends.py` on a 24-core machine. Read the shape,
not the digits: another machine gives other numbers.

<!-- bench:machine:start -->
The run used Python 3.14.6 on 16 CPUs, with a one-minute load average of 29.0 at the start. The machine was under load, so only the shape of the numbers is reliable. Each time is the median of 5 runs.
<!-- bench:machine:end -->

## The first call costs most

The first call of a backend imports its engine and loads its data or model.
Every later call reuses them. This script times both calls for dizione, which
loads its dictionary on the first read:

```python
import time
from scriptconv.phonemizers import Phonemizer, get_phonemizer

start = time.process_time()
backend = get_phonemizer(Phonemizer.DIZIONE)
backend.phonemize_string("The keeper lit the lamp.", "en-US")
first = time.process_time() - start

start = time.process_time()
backend.phonemize_string("The keeper lit the lamp.", "en-US")
warm = time.process_time() - start
```

The table gives the process time of each call in a fresh interpreter, the
median of five runs. The first call holds the import and the construction of
the backend.

<!-- bench:first:start -->
| Backend | First call | Warm call |
|---|---|---|
| `graphemes` | 75 ms | 0.02 ms |
| `dizione` | 956 ms | 0.34 ms |
<!-- bench:first:end -->

A service builds its backend once at start-up and calls it once on a short
text, so the first user request finds it warm. The module function `phonemize`
builds a backend on each call. It is fine for a script, and a loop should keep
the backend from `phonemizer_for_lang` instead.

## Time grows with the length of the text

The table gives the process time of `TextFrontend.phonemize_flat` on English
prose that repeats six sentences. Each text is the longest that ends at a
sentence end within 100, 1,000, 5,000 or 10,000 characters. The times are the
median of five runs after one warm-up call. The graphemes backend reads
sentence by sentence and costs about the same for each character. dizione reads
the whole text, and its cost for each character rises with the length, which is
why the frontend cuts a long text (see [the whole-text limit](#the-whole-text-limit)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/frontend-length-dark.svg">
  <img alt="Process time to phonemize 10,000 characters of English prose: graphemes 38 ms, dizione 160 ms. Each curve rises with the length." src="img/frontend-length.svg">
</picture>

`img/plot_frontend_length.py` makes this figure from `benchmarks/results/frontend.json`.

<!-- bench:length:start -->
| Characters | `graphemes` | `dizione` |
|---|---|---|
| 82 | 0.51 ms | 0.87 ms |
| 972 | 3.51 ms | 8.39 ms |
| 4,987 | 21 ms | 61 ms |
| 10,000 | 38 ms | 160 ms |
<!-- bench:length:end -->

The methods `phonemize_lazy` and `segments` give the first sentence before
they read the rest. The table gives the time at which the first list and the
last list of `phonemize_lazy` arrive, for the longest text and the graphemes
backend. A voice that speaks as it reads should use `phonemize_lazy`. See
[frontend.md](frontend.md#chunk-size) for the chunk sizes.

<!-- bench:lazy:start -->
| Characters | Lists | First list | Last list |
|---|---|---|---|
| 10,000 | 349 | 3.57 ms | 29 ms |
<!-- bench:lazy:end -->

`scripts/bench_frontend.py` measures all three tables. Run it from the
repository root, and it rewrites the file and the tables:

```bash
python scripts/bench_frontend.py
```

`python scripts/bench_frontend.py --check` fails when a table differs from
`benchmarks/results/frontend.json`.

## Backends differ by two orders of magnitude

The script `scripts/time_owner_backends.py` reads about 10,000 characters of
prose with each backend that reads text with its own rules, in five runs,
and reports the median. The figure shows the medians of two runs of the
script.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="img/owner-backend-timing-dark.svg">
  <img alt="Milliseconds to read 10,000 characters, run 1 and run 2: shami 87 and 76, the fastest; arbtok 9,399 and 8,001, the slowest. dizione 297 and 179, euskaphone 406 and 426, tugaphone 637 and 674." src="img/owner-backend-timing.svg">
</picture>

`img/plot_owner_backend_timing.py` makes this figure from `scripts/time_owner_backends.txt`.

*Figure: milliseconds for one read of 10,000 characters, on a log scale. Read
the spread: arbtok, which restores the tashkeel before it transcribes, takes about 9 s where
shami takes under 0.1 s, so the choice of backend decides whether a long text
must be cut into chunks.*

## The whole-text limit

A backend that sets `reads_whole_text` gets the entire text in one call. The
cost of a dense text, one full of dates and prices, does not grow in a straight
line, and a blank line or a quotation mark adds more. The frontend therefore
cuts a text of more than `WHOLE_TEXT_LIMIT` characters at its paragraph breaks
before it passes the text to such a backend.

```python
from scriptconv.frontend import FrontendConfig, WHOLE_TEXT_LIMIT

WHOLE_TEXT_LIMIT                                    # 1750
FrontendConfig("en-US").whole_text_limit            # 1750
```

The limit comes from the steady-mode timing in
`scripts/time_owner_backends.txt`: every dizione call on dense English text
stays under 100 ms up to 1,750 characters, and at 2,000 one run took 100.5 ms. Set
`FrontendConfig.whole_text_limit` to a larger number, or to `None`, to turn
the cut off for offline work.

## Measure on your own machine

The script needs a directory with `en.txt`, `pt.txt`, `eu.txt` and `ar.txt`,
each with at least 10,000 characters of plain prose, and the extras of the
backends it times. A backend whose extra is missing is reported and skipped.

```bash
python scripts/time_owner_backends.py PROSE_DIR
```

---
[← Prev](offline.md) · [Home](index.md) · [Next →](sentence-gate.md)
