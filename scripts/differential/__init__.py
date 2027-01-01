"""Record what scriptconv gives for a fixed corpus, and compare two records.

    python scripts/differential record --out FILE [--pinned] [--tree DIR] [--backends a,b] [--corpus PATH]
    python scripts/differential compare A B
    python scripts/differential symbols --out FILE [--tree DIR]

``record`` reads the ``scriptconv`` of *--tree*, which is the repository of this package when the
option is absent. It stops when Python imports another copy, and it prints the path of the copy
that it read. The pinned records depend on scriptconv and linguatag alone: the sentence split,
the normaliser, the diacritizer and the installed versions are stand-ins of this package, and the
scriptconv version is written as ``<version>``. The environment backends depend on installed
engines. ``compare`` exits with 1 when a record differs or is in one file only, and with 2 when a
file is not a complete record file.

The first line of a record file is a header with the linguatag version and the record count. Each
other line is one JSON record, ``{"k": key, "r": result}``. The key is the record type, then
``backend``, ``lang``, ``chunk``, ``keep_punctuation`` and ``line``, with ``""`` where the type has
none. ``line`` is the line number in the corpus, so a line added to the corpus goes at its end.
The result ``{"same_as": "<chunk>/<0 or 1>"}`` stands for the result of the same backend, language
and line at that chunk size and flag; ``compare`` reads it back. A field of a segment that holds
its default is not written. A result that repeats the input or another result of the same record
is not written either: ``lazy`` and ``joined`` where they agree with ``segments``, ``prepare`` and
a text function where they return the line. ``flat``, which does not depend on the chunk size, is
in the ``none`` record.

``symbols`` writes the keys of the notation and script-label tables of a tree to
``tests/differential/symbols.json``. ``record`` reads that file, so the records stay the same when
a table moves or changes its name. Write the file again when a table gains an entry.
"""
