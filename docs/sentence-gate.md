# Gate a frontend stage with sentences

<!-- agent-hint
covers: how to measure whether a frontend stage makes the phonemes better than orthography2ipa alone
source: scriptconv/testing/compare.py
generated: no
verify: python scripts/check_doc_page.py docs/sentence-gate.md
see: docs/extending.md, docs/frontend.md
-->

A frontend stage stays only when it makes the output better than
orthography2ipa alone. The module `scriptconv.testing.compare` measures this
for each stage. Install it with the `test` extra.

The input is a TSV sentence set with this header row:

```
id	lang	category	text	expected_ipa	source	tier
```

The category is `plain`, `number`, `date`, `abbreviation`, `homograph` or
`contact`. The tier is `gold` or `silver`.

Run the gate on one language:

```bash
python -m scriptconv.testing.compare --lang pt-PT \
    --tsv sentences.tsv --backend mypackage.frontend:backend \
    --stages homographs:homograph
```

`--backend` takes a scriptconv phonemizer name, or `module:attribute` for
your own backend. A backend is any object with a
`phonemize(text, lang) -> list[list[str]]` method. Each item of `--stages` is
a stage name and the category that the stage must improve.

The gate counts the phoneme error rate (PER) for each category. The PER is
the edit distance from the backend output to `expected_ipa`, divided by the
segment count of `expected_ipa`.

A stress mark is one segment, because stress changes what a voice says.
Spaces, syllable marks and tie bars are not segments, so `t͡s` and `ts` are
the same. This is a known limit: the PER cannot tell an affricate from a stop
followed by a fricative, such as Polish `czy` [t͡ʂɨ] and `trzy` [tʂɨ].

The gain of a stage is the PER without the stage minus the PER with it. A
positive gain is good.

A stage passes when both of these are true:

- In its own category, the gain is more than the noise. The noise is the
  largest error change in one row, between the backend with the stage and
  the backend without it, divided by the segment count of the category. So a
  gain passes only when more than one sentence carries it. A homograph stage
  that fixes one vowel in each of 30 sentences passes. A stage that fixes
  five segments in one sentence does not pass.
- In each other category, the loss is one segment at most: the gain is at
  least minus 1 divided by the segment count of that category. An ablation
  is deterministic, so a larger loss is real harm. A stage that deletes one
  sentence in another category fails.

To switch a stage off, the gate calls `backend.without(stage)`. This method
returns the same backend without that stage. When a backend has no `without`
method, the gate prints `not ablatable` for each stage. No backend in
scriptconv has `without`, so a stage gate needs a backend that you write, and
a scriptconv backend name gives only the comparison with orthography2ipa.

The output gives the rows read, scored and skipped, with the reason for
each skip. A row of another language is a filter. These rows are defects,
and the gate fails:

- A row with a wrong column count, an unknown category or an unknown tier.
- A row with an empty `text`, or an `expected_ipa` with no segments.
- A row with the `id` or the `text` of an earlier row. A repeated sentence
  would count as many sentences and loosen the noise of its category.

Give `--allow-skips` to score the other rows.

The gate scores gold rows and silver rows apart, and puts the tier at the
start of each line. Only gold rows decide the exit status. The last line is
`gate: PASS` or `gate: FAIL` with the reasons. The exit status is 1 when one
of these is true:

- A gold verdict fails.
- A gold stage is not ablatable, or has no gold rows in its own category.
- `--stages` is empty, or the set has no gold rows.
- The gold `full_vs_o2i` of a category is negative, so the backend is worse
  than orthography2ipa alone.
- A row has a defect and `--allow-skips` is not given, or no row is scored.

The exit status is 2 for a usage error, such as a missing file, a wrong
header, an unknown backend or an unknown stage.

---
[← Prev](performance.md) · [Home](index.md) · [Next →](extending.md)
