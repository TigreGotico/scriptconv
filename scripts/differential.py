#!/usr/bin/env python3
"""Record what scriptconv gives for a fixed corpus, and compare two records.

    python scripts/differential.py record --out FILE [--pinned] [--backends a,b] [--corpus PATH]
    python scripts/differential.py compare A B

``record`` reads the ``scriptconv`` that Python imports, so ``PYTHONPATH`` selects the tree.
The pinned backends give output that depends on scriptconv and linguatag alone: the sentence
split, the normaliser and the diacritizer are stand-ins of this script, and the scriptconv
version is written as ``<version>``. The environment backends depend on installed engines.
``compare`` exits with 1 when a record differs or is in one file only.

A record is one JSON line, ``{"k": key, "r": result}``. The key is the record type, then
``backend``, ``lang``, ``chunk``, ``keep_punctuation`` and ``line``, with ``""`` where the type
has none. The result ``{"same_as": "<chunk>/<0 or 1>"}`` stands for the result of the same
backend, language and line at that chunk size and flag; ``compare`` reads it back.
A field of a segment that holds its default is not written. A result that repeats the input or
another result of the same record is not written either: ``lazy`` and ``joined`` where they agree
with ``segments``, ``prepare`` and a text function where they return the line. ``flat``, which
does not depend on the chunk size, is in the ``none`` record.
"""
import argparse
import collections.abc
import contextlib
import dataclasses
import enum
import importlib.machinery
import json
import logging
import os
import re
import sys
import types
from pathlib import Path

import scriptconv
from scriptconv import notation
from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend, spoken_normalizer
from scriptconv.graph import ConversionGraph
from scriptconv.phonemizers import (Alphabet, Phonemizer, Segment, UnreadRun, get_phonemizer,
                                    get_phonemizer_class)
from scriptconv.phonemizers.base import (BasePhonemizer, GraphemePhonemizer, UnicodeCodepointPhonemizer,
                                         join_sentences, split_clauses)
from scriptconv.version import VERSION_STR

CORPUS = Path(__file__).resolve().parent.parent / "tests" / "differential" / "corpus.tsv"
COMBOS = [(chunk, keep) for chunk in Chunk for keep in (False, True)]
KEY_FIELDS = ("type", "backend", "lang", "chunk", "keep_punctuation", "line")


# ---------------------------------------------------------------------------
# corpus


@dataclasses.dataclass(frozen=True)
class Line:
    number: int
    lang: str
    text: str
    tags: tuple


_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|U([0-9a-fA-F]{8})|(.))")


def _unescape(match):
    code = match[1] or match[2]
    return chr(int(code, 16)) if code else {"n": "\n", "r": "\r", "t": "\t", "\\": "\\"}[match[3]]


def read_corpus(path):
    """The lines of a ``lang<TAB>text<TAB>tags`` file; ``#`` starts a comment line."""
    lines = []
    for number, row in enumerate(Path(path).read_text(encoding="utf-8").split("\n"), 1):
        if not row or row.startswith("#"):
            continue
        lang, text, *tags = row.split("\t")
        lines.append(Line(number, lang, _ESCAPE.sub(_unescape, text),
                          tuple(tags[0].split(",")) if tags else ()))
    return lines


# ---------------------------------------------------------------------------
# stand-ins for the modules that scriptconv imports on first use

# A closing quote or bracket that stands after a space stays with its sentence.
_SENTENCE_END = re.compile(r"(?<=[.!?\u2026\u3002\uff01\uff1f\u061f])\s+(?![\s\u00bb\u203a\u201d\u2019)\]])|\n+")
_DIGITS = "zero one two three four five six seven eight nine".split()


def _sentence_tokenize(text):
    return [part for part in (raw.strip() for raw in _SENTENCE_END.split(text)) if part]


def _normalize(text, lang, say_as=None, params=None):
    if "\u00a7" in text:
        raise ValueError("no reading for the section sign")
    if say_as is not None:
        return f"{say_as.interpret_as} {text}"
    text = text.replace("Dr.", "Doctor").replace("%", " percent")
    return re.sub(r"[0-9]", lambda digit: f" {_DIGITS[int(digit[0])]} ", text).replace("  ", " ").strip()


def _normalizer_unread(text, lang, params=None):
    return [UnreadRun(match[0], match.start(), match.end(), "normalizer")
            for match in re.finditer(r"[$\u20ac\u00a3\u00b0#@]+", text)]


class _Diacritizer:
    def __init__(self, model, waqf=False, allow_restoration=False):
        pass

    def diacritize(self, text):
        if "\u0640" in text:
            raise ValueError("no marks for a tatweel")
        return re.sub("([\u0628\u062a\u0643\u0644\u0645])", "\\1\u064e", text)


def _module(name, **members):
    module = types.ModuleType(name)
    module.__spec__ = importlib.machinery.ModuleSpec(name, None)
    module.__dict__.update(members)
    return module


_STAND_INS = {
    "quebra_frases": _module("quebra_frases", sentence_tokenize=_sentence_tokenize),
    "text2tashkeel": _module("text2tashkeel", Diacritizer=_Diacritizer),
    "text2spoken": _module("text2spoken", normalize=_normalize, unread=_normalizer_unread,
                           distributions=lambda lang: [], SayAs=types.SimpleNamespace,
                           FrozenMap=dict, NormalizationParams=types.SimpleNamespace),
}


@contextlib.contextmanager
def _stand_ins():
    saved = {name: sys.modules.get(name) for name in _STAND_INS}
    sys.modules.update(_STAND_INS)
    try:
        yield
    finally:
        for name, module in saved.items():
            if module is None:
                del sys.modules[name]
            else:
                sys.modules[name] = module


# ---------------------------------------------------------------------------
# stub backends

# What the hook, table and unread stubs cannot read: Greek letters and emoji.
_UNREADABLE = re.compile("[\u0370-\u03ff\U0001f300-\U0001faff]+")


def _table(marks):
    """The symbols a stub writes for *marks*: ``%`` and ``&`` read as words, apostrophes are dropped."""
    symbols = []
    if not marks.endswith(");"):
        for char in marks:
            if char in "%&":
                symbols += [" ", char, char]
            elif not char.isspace() and char not in "'\u2019":
                symbols.append(char)
    return Segment(tuple(symbols), streams={"stress": (0,) * len(symbols)})


class CapitalStub(BasePhonemizer):
    """The text in capitals; the base class does the rest."""

    script_languages = {"Latn": "en"}
    clause_mark_langs = frozenset({"en-US"})

    def phonemize_string(self, text, lang):
        return text.upper()


class HookStub(BasePhonemizer):
    """Runs both frontend stages as hooks."""

    accepted_hooks = frozenset({"normalize", "diacritize"})

    def phonemize_string(self, text, lang):
        hooks = self.hooks(lang)
        for stage in ("normalize", "diacritize"):
            if stage in hooks:
                text = hooks[stage](text)
        return _UNREADABLE.sub("", text).upper()


class OwnedStub(BasePhonemizer):
    """Owns ``normalize``, cuts no sentence after a title, drops some text and has a mark table."""

    owned_stages = frozenset({"normalize"})

    def phonemize_string(self, text, lang):
        return _UNREADABLE.sub("", text).strip().upper()

    def unread(self, text, lang):
        return tuple(UnreadRun(match[0], match.start(), match.end(), "backend")
                     for match in _UNREADABLE.finditer(text))

    def continues_sentence(self, before, after, lang):
        return before.endswith(("Dr.", "apto.", "Sr."))

    def mark_symbols(self, marks):
        return _table(marks)


class WholeStub(OwnedStub):
    """Reads the whole text and reports its clauses, with a ``stress`` stream."""

    owned_stages = frozenset({"normalize", "diacritize"})
    reads_whole_text = True

    def phonemize_segments(self, text, lang):
        paragraphs = re.split(r"\n\s*\n", text)
        for number, paragraph in enumerate(paragraphs, 1):
            sentences = _sentence_tokenize(paragraph)
            for index, sentence in enumerate(sentences, 1):
                clauses = split_clauses(sentence)
                for count, (clause, mark) in enumerate(clauses, 1):
                    symbols = tuple(self.phonemize_string(self.remove_punctuation(clause), lang))
                    ends = count == len(clauses)
                    yield Segment(symbols, mark, ends, {"stress": (1,) * len(symbols)},
                                  ends and index == len(sentences) and number < len(paragraphs),
                                  text=clause.strip())

    def word_break(self):
        return Segment((" ",), streams={"stress": (2,)})


def _bounded(text, mark, ends_sentence):
    symbols = ("<bos>", *text.upper(), "<eos>")
    # a clause with a degree sign lacks the stream, which join_sentences of the segments refuses
    streams = {} if "\u00b0" in text else {"language_ids": (1, *(2,) * len(text.upper()), 3)}
    return Segment(symbols, mark, ends_sentence, streams, bounded=True, text=text)


class BoundedStub(BasePhonemizer):
    """One bounded segment for each sentence it reads."""

    SUPPORTED_ALPHABETS = (Alphabet.IPA, Alphabet.UNICODE)

    def phonemize_string(self, text, lang):
        return text.upper()

    def phonemize_lazy(self, text, lang):
        for sentence in _sentence_tokenize(text):
            yield list(sentence.upper())

    def phonemize_segments(self, text, lang):
        for sentence in _sentence_tokenize(text):
            yield _bounded(sentence.strip(), None, True)

    def word_break(self):
        return Segment((" ",), streams={"language_ids": (9,)})


class WholeBoundedStub(BoundedStub):
    """Reads the whole text and gives one bounded segment for each clause."""

    owned_stages = frozenset({"normalize"})
    reads_whole_text = True

    def phonemize_segments(self, text, lang):
        for sentence in _sentence_tokenize(text):
            clauses = split_clauses(sentence)
            for count, (clause, mark) in enumerate(clauses, 1):
                yield _bounded(clause.strip(), mark, count == len(clauses))

    def mark_symbols(self, marks):
        return _table(marks)


# ---------------------------------------------------------------------------
# backends

_DIACRITIZER = Stages(diacritizer_model="differential")


def _casing(text):
    return text.replace("o", "\u014d")


def _config(line_lang, keep, **kwargs):
    kwargs.setdefault("stages", _DIACRITIZER)
    return FrontendConfig(line_lang, keep_punctuation=keep, **kwargs)


# name -> (backend factory, FrontendConfig arguments)
PINNED = {
    "graphemes": (GraphemePhonemizer, lambda: {}),
    "unicode": (UnicodeCodepointPhonemizer, lambda: {"normalizer": spoken_normalizer(),
                                                     "alphabet": Alphabet.UNICODE}),
    "stub": (CapitalStub, lambda: {"normalizer": spoken_normalizer(),
                                   "stages": Stages(diacritizer_model="differential", casing=_casing)}),
    "stub-hooks": (HookStub, lambda: {"normalizer": spoken_normalizer(), "strict": True}),
    "stub-owned": (OwnedStub, lambda: {"phonemizer_lang": "lfn",
                                       "stages": Stages(diacritizer_model="differential", casing=_casing)}),
    "stub-whole": (WholeStub, lambda: {"normalizer": spoken_normalizer()}),
    "stub-bounded": (BoundedStub, lambda: {"normalizer": spoken_normalizer()}),
    "stub-whole-bounded": (WholeBoundedStub, lambda: {}),
}

# name -> (alphabet, languages it gets; None is every language)
ENVIRONMENT = {
    "orthography2ipa": ("ipa", ("en-US", "ca", "fr", "es", "pt-PT", "eu", "ru", "kab", "mwl")),
    "mwl_phonemizer": ("ipa", ("mwl",)),
    "barranquenho": ("ipa", ("ext-PT-x-barrancos",)),
    "epitran": ("ipa", ("fr", "es", "pt-PT", "ru", "ar")),
    "gruut": ("ipa", ("en-US", "ca", "fr", "ru")),
    "tugaphone": ("ipa", ("pt-PT",)),
    "euskaphone": ("ipa", ("eu",)),
    "dizione": ("ipa", ("en-US",)),
    "shami": ("ipa", ("ar", "en-US")),
    "vosk": ("vosk", ("ru",)),
    "openjtalk": ("hepburn", ("ja",)),
    "jieba": ("hanzi", ("zh",)),
    "pypinyin": ("ipa", ("zh",)),
    "xpinyin": ("ipa", ("zh",)),
    "g2pm": ("ipa", ("zh",)),
    "f5tts_char": ("unicode", None),
    "f5tts_pinyin": ("unicode", None),
    "matoub_kab": ("ipa", ("kab",)),
}


def _registry_backend(name):
    """The backend, its languages and its config arguments for a registry id."""
    if name in ENVIRONMENT:
        alphabet, langs = ENVIRONMENT[name]
    else:
        supported = get_phonemizer_class(Phonemizer(name)).SUPPORTED_ALPHABETS
        alphabet = "ipa" if supported is None or Alphabet.IPA in supported else supported[0].value
        langs = None
    return (lambda: get_phonemizer(Phonemizer(name), Alphabet(alphabet)), langs,
            lambda: {"alphabet": Alphabet(alphabet), "stages": Stages(diacritize=False)})


# ---------------------------------------------------------------------------
# records


def _plain(value):
    """*value* as JSON types; a dataclass field that holds its default is left out."""
    if isinstance(value, enum.Enum):
        return value.value
    if dataclasses.is_dataclass(value):
        out = {}
        for field in dataclasses.fields(value):
            item = getattr(value, field.name)
            default = (field.default_factory() if field.default_factory is not dataclasses.MISSING
                       else field.default)
            if default is dataclasses.MISSING or item != default:
                out[field.name] = _plain(item)
        return out
    if isinstance(value, collections.abc.Mapping):
        return {str(_plain(key)): _plain(item) for key, item in value.items()}
    if isinstance(value, (set, frozenset)):
        return sorted(map(_plain, value))
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


def _call(function, *args, **kwargs):
    """The result of *function*, or the exception it raises, as JSON types."""
    try:
        return _plain(function(*args, **kwargs))
    except Exception as e:
        return {"error": type(e).__name__, "message": re.sub(r"0x[0-9a-f]+", "0x", str(e))}


def _frontend_result(frontend, text, chunk):
    stages = Stages(chunk=chunk)
    segments = _call(lambda: list(frontend.segments(text, stages)))
    joined = _call(lambda: list(frontend.segments(text, stages, join_sentences=True)))
    lazy = _call(lambda: list(frontend.phonemize_lazy(text, stages)))
    prepared = _call(frontend.prepare, text, stages)
    phonemes = [s.get("phonemes", []) for s in segments] if isinstance(segments, list) else None
    result = {"segments": segments}
    if joined != segments:
        result["joined"] = joined
    if lazy != phonemes:
        result["lazy"] = lazy
    if prepared != text:
        result["prepare"] = prepared
    if chunk == Chunk.NONE:
        flat = _call(frontend.phonemize_flat, text, stages)
        if phonemes is None or len(phonemes) != 1 or flat != phonemes[0]:
            result["flat"] = flat
    return result


def _identity(frontend):
    identity = frontend.identity()
    if identity.revision is not None:
        identity = dataclasses.replace(identity, revision=identity.revision.replace(
            f"scriptconv=={VERSION_STR}", "scriptconv==<version>"))
    if identity.version == VERSION_STR:
        identity = dataclasses.replace(identity, version="<version>")
    return identity


def _extras(frontend, text):
    """The frontend paths that one line per backend is enough for."""
    graph = ConversionGraph()
    frontend.register(graph)
    diacritized = frontend.with_backend(frontend.backend)
    diacritized.config = dataclasses.replace(frontend.config, stages=Stages(diacritize=True, lang="en-US"))
    return {"identity": _call(_identity, frontend),
            "identity_default_diacritizer": _call(_identity, diacritized),
            "identity_differs_from": _call(lambda: list(frontend.identity().differs_from(
                frontend.backend.identity("en-US")))),
            "phonemize": _call(frontend.phonemize, text),
            "from_config": _call(lambda: TextFrontend(dataclasses.replace(
                frontend.config, phonemizer=Phonemizer.GRAPHEMES)).phonemize_flat(text)),
            "chunk_word": _call(Stages, chunk="word"),
            "word_break": _call(frontend.backend.word_break),
            "graph": _call(lambda: list(graph.convert(text, "text", frontend.config.alphabet.value))),
            "with_backend": _call(frontend.with_backend(frontend.backend).phonemize_flat, text),
            "say_as": _call(frontend.say_as, text, "characters"),
            "say_as_lang": _call(frontend.say_as, text, "cardinal", lang="pt-PT")}


def _selected(name, line, combo, names):
    """Whether a pinned backend reads *line* with *combo*.

    A line tagged ``lang`` goes through one backend at one chunk size and flag, and
    both turn with the line number. A line tagged ``long`` goes through every backend
    at one chunk size and flag, which turn with the backend. Every other line gets the
    full product.
    """
    if "long" in line.tags:
        return combo == COMBOS[(line.number + names.index(name)) % len(COMBOS)]
    if "lang" not in line.tags:
        return True
    turn = line.number % len(names)
    return name == names[turn] and combo == COMBOS[(line.number // len(names)) % len(COMBOS)]


def _backend_records(name, factory, make_config, lines, combos_of):
    """The frontend records of one backend."""
    frontends = {}
    for line in lines:
        written = {}
        for chunk, keep in combos_of(line):
            key = {"type": "frontend", "backend": name, "lang": line.lang, "chunk": chunk.value,
                   "keep_punctuation": keep, "line": line.number}
            if (line.lang, keep) not in frontends:
                try:
                    frontend = TextFrontend(_config(line.lang, keep, **make_config()), factory())
                except Exception as e:
                    # a backend that cannot be built gives its error as the result of every line
                    frontends[line.lang, keep] = {"error": type(e).__name__, "message": str(e)}
                else:
                    frontends[line.lang, keep] = frontend
                    yield {"type": "backend", "backend": name, "lang": line.lang, "keep_punctuation": keep,
                           "result": _extras(frontend, line.text)}
            frontend = frontends[line.lang, keep]
            result = (_frontend_result(frontend, line.text, chunk) if isinstance(frontend, TextFrontend)
                      else frontend)
            text = json.dumps(result, ensure_ascii=False, sort_keys=True)
            if text in written:
                yield {**key, "result": {"same_as": written[text]}}
            else:
                written[text] = f"{chunk.value}/{int(keep)}"
                yield {**key, "result": result}


_CONVERTERS = [name for name in notation.__all__ if name.endswith("_to_ipa") or name.startswith("ipa_to_")
               or name in ("buckwalter_to_arabic", "arabic_to_buckwalter")]


def _notation_results(line):
    """Every converter that reads the notation of *line*, tagged ``notation:<name>``."""
    source = next(tag.split(":")[1] for tag in line.tags if tag.startswith("notation:"))
    results = {}
    for name in _CONVERTERS:
        if name.startswith("ipa_to_"):
            reads = "ipa"
        elif name == "iqra_halabi_to_ipa":
            reads = "halabi"
        elif name == "xsampa_to_ipa":
            reads = "x-sampa"
        else:
            reads = name.split("_to_")[0]
        if reads != source:
            continue
        function = getattr(notation, name)
        results[name] = _call(function, line.text)
        for errors in ("strict", "replace", "ignore"):
            results[f"{name} {errors}"] = _call(function, line.text, errors=errors)
        if name in ("arpa_to_ipa", "ipa_to_arpa"):
            results[f"{name} stress"] = _call(function, line.text, stress=True)
        if name == "halabi_to_ipa":
            results[f"{name} tokens"] = _call(function, line.text.split())
    for target in notation.Notation:
        results[f"convert {target.value}"] = _call(scriptconv.convert, line.text, source, target.value)
    results["convert_batch"] = _call(lambda: list(scriptconv.convert_batch([line.text], source, "ipa")))
    return results


def _text_results(line):
    """The text functions of one line, without those that return the line."""
    text = line.text

    def joined(keep):
        return join_sentences([[clause, mark] if mark else [clause] for clause, mark in split_clauses(text)],
                              keep_punctuation=keep)

    results = {
        "split_clauses": _call(split_clauses, text),
        "join_sentences": _call(joined, True),
        "match_lang": _call(BasePhonemizer.match_lang, line.lang, ["en-US", "pt-PT", "ar", "zh-CN", "fr-FR"]),
        "detect_script": _call(scriptconv.detect_script, text),
        "lang_to_script": _call(scriptconv.lang_to_script, line.lang),
        "looks_like_ipa": _call(scriptconv.looks_like_ipa, text),
        "decompose_hangul": _call(scriptconv.decompose_hangul, text),
        "decompose_hangul conjoining": _call(scriptconv.decompose_hangul, text, "conjoining", True),
        "hira_to_kana": _call(scriptconv.hira_to_kana, text),
        "kana_to_hira": _call(scriptconv.kana_to_hira, text),
        "to_cangjie": _call(scriptconv.to_cangjie, text[:200]),
    }
    bare = _call(joined, False)
    if bare != results["join_sentences"]:
        results["join_sentences bare"] = bare
    if {"mark", "quote", "break", "combining", "translit"} & set(line.tags):
        results.update(_direct_results(line))
    return {name: value for name, value in results.items() if value != text}


def _direct_results(line):
    """The calls that a consumer makes on a backend, with no frontend."""
    results = {}
    for keep in (False, True):
        for name, backend in (("graphemes", GraphemePhonemizer()), ("stub", CapitalStub())):
            backend.keep_punctuation = keep
            results[f"{name} to_list {int(keep)}"] = _call(backend.phonemize_to_list, line.text, line.lang)
    results["graphemes plus"] = _call(GraphemePhonemizer(stress_notation="plus").phonemize_string,
                                      line.text, line.lang)
    results["stub phonemize"] = _call(CapitalStub().phonemize, line.text, line.lang)
    return results


def _pure_records(lines):
    for line in lines:
        yield {"type": "text", "line": line.number, "lang": line.lang, "result": _text_results(line)}
        if any(tag.startswith("notation:") for tag in line.tags):
            yield {"type": "notation", "line": line.number, "result": _notation_results(line)}
    yield {"type": "tables", "result": {
        "can_convert": [f"{a.value}>{b.value}" for a in notation.Notation for b in notation.Notation
                        if scriptconv.can_convert(a, b)],
        "NOTATION_INFO": _call(lambda: scriptconv.NOTATION_INFO)}}


def _readings_records(lines):
    """The functions that read an installed dictionary."""
    for line in lines:
        if line.lang == "zh":
            yield {"type": "readings", "line": line.number, "result": {
                "to_pinyin": _call(scriptconv.to_pinyin, line.text),
                "to_bopomofo": _call(scriptconv.to_bopomofo, line.text)}}


def records(lines, backends=None, pinned=False):
    """Every record of *lines*. *backends* names pinned stubs or registry ids; *pinned* drops the rest."""
    names = backends or list(PINNED) + ([] if pinned else list(ENVIRONMENT))
    pinned_names = [name for name in names if name in PINNED]
    # a notation line holds codes, not a text for a voice
    spoken = [line for line in lines if not any(tag.startswith("notation:") for tag in line.tags)]
    with _stand_ins():
        yield from _pure_records(lines)
        for name in pinned_names:
            factory, make_config = PINNED[name]
            yield from _backend_records(
                name, factory, make_config, spoken,
                lambda line: [combo for combo in COMBOS if _selected(name, line, combo, pinned_names)])
    if not pinned:
        yield from _readings_records(spoken)
    for name in names:
        if name not in PINNED:
            factory, langs, make_config = _registry_backend(name)
            yield from _backend_records(
                name, factory, make_config, [line for line in spoken if langs is None or line.lang in langs],
                lambda line: COMBOS)


def _key(record):
    return [record.get(field, "") for field in KEY_FIELDS]


def write(path, items):
    rows = sorted(((_key(item), item["result"]) for item in items), key=lambda row: repr(row[0]))
    with open(path, "w", encoding="utf-8") as out:
        for key, result in rows:
            out.write(json.dumps({"k": key, "r": result}, ensure_ascii=False, sort_keys=True,
                                 separators=(",", ":")) + "\n")
    return len(rows)


def load(path):
    """``{key: result}`` of a record file, with each ``same_as`` read back."""
    with open(path, encoding="utf-8") as source:
        found = {tuple(record["k"]): record["r"] for record in map(json.loads, source)}
    for key, result in found.items():
        if isinstance(result, dict) and "same_as" in result:
            chunk, keep = result["same_as"].split("/")
            found[key] = found[(*key[:3], chunk, keep == "1", key[5])]
    return found


def _first_difference(a, b, path="result"):
    """The path and the two values at the first place where *a* and *b* differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        for name in sorted(a.keys() | b.keys()):
            if a.get(name) != b.get(name):
                return _first_difference(a.get(name), b.get(name), f"{path}.{name}")
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for index, (x, y) in enumerate(zip(a, b)):
            if x != y:
                return _first_difference(x, y, f"{path}[{index}]")
    return path, a, b


def describe(key, a, b):
    """One difference in a readable form."""
    name = " ".join(f"{field}={value!r}" for field, value in zip(KEY_FIELDS, key) if value != "")
    path, x, y = _first_difference(a, b)
    return (f"{name}\n  at {path}\n  A: {json.dumps(x, ensure_ascii=False)[:300]}"
            f"\n  B: {json.dumps(y, ensure_ascii=False)[:300]}")


def compare(path_a, path_b):
    a, b = load(path_a), load(path_b)
    differ = [key for key in sorted(a.keys() & b.keys(), key=repr) if a[key] != b[key]]
    only_a, only_b = sorted(a.keys() - b.keys(), key=repr), sorted(b.keys() - a.keys(), key=repr)
    print(f"records: A {len(a)}, B {len(b)}; differ {len(differ)}; only in A {len(only_a)}, only in B {len(only_b)}")
    for label, keys in (("A", only_a), ("B", only_b)):
        for key in keys[:10]:
            print(f"only in {label}: {key}")
    for key in differ[:10]:
        print(describe(key, a[key], b[key]))
    return 1 if differ or only_a or only_b else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("record", help="write the records of one tree")
    record.add_argument("--out", required=True)
    record.add_argument("--corpus", default=CORPUS)
    record.add_argument("--backends", help="comma-separated stub names or registry ids")
    record.add_argument("--pinned", action="store_true", help="only what depends on scriptconv alone")
    two = commands.add_parser("compare", help="compare two record files")
    two.add_argument("a")
    two.add_argument("b")
    args = parser.parse_args(argv)
    if args.command == "compare":
        return compare(args.a, args.b)
    # no record downloads a model; set before a backend imports huggingface_hub
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    logging.disable(logging.CRITICAL)
    lines = read_corpus(args.corpus)
    backends = args.backends.split(",") if args.backends else None
    count = write(args.out, records(lines, backends, args.pinned))
    print(f"{len(lines)} corpus lines, {count} records, scriptconv from {Path(scriptconv.__file__).parent}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
