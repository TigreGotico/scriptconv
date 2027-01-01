"""The records of the functions that need no backend."""
import scriptconv
from differential.common import call
from differential.stubs import CapitalStub
from scriptconv import conventions, diacritics, notation, scripts
from scriptconv.frontend import Stages
from scriptconv.graph import ConversionGraph
from scriptconv.phonemizers import Alphabet
from scriptconv.phonemizers.base import (
    BasePhonemizer,
    GraphemePhonemizer,
    join_sentences,
    split_clauses,
)

_CONVERTERS = [name for name in notation.__all__ if name.endswith("_to_ipa") or name.startswith("ipa_to_")
               or name in ("buckwalter_to_arabic", "arabic_to_buckwalter")]


def notation_results(line):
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
        results[name] = call(function, line.text)
        for errors in ("strict", "replace", "ignore"):
            results[f"{name} {errors}"] = call(function, line.text, errors=errors)
        if name in ("arpa_to_ipa", "ipa_to_arpa"):
            results[f"{name} stress"] = call(function, line.text, stress=True)
        if name == "halabi_to_ipa":
            results[f"{name} tokens"] = call(function, line.text.split())
    for target in notation.Notation:
        results[f"convert {target.value}"] = call(scriptconv.convert, line.text, source, target.value)
    results["convert_batch"] = call(lambda: list(scriptconv.convert_batch([line.text], source, "ipa")))
    return results


def text_results(line):
    """The text functions of one line, without those that return the line."""
    text = line.text

    def joined(keep):
        return join_sentences([[clause, mark] if mark else [clause] for clause, mark in split_clauses(text)],
                              keep_punctuation=keep)

    results = {
        "split_clauses": call(split_clauses, text),
        "join_sentences": call(joined, True),
        "detect_script": call(scriptconv.detect_script, text),
        "looks_like_ipa": call(scriptconv.looks_like_ipa, text),
        "decompose_hangul": call(scriptconv.decompose_hangul, text),
        "decompose_hangul conjoining": call(scriptconv.decompose_hangul, text, "conjoining", True),
        "hira_to_kana": call(scriptconv.hira_to_kana, text),
        "kana_to_hira": call(scriptconv.kana_to_hira, text),
        "to_cangjie": call(scriptconv.to_cangjie, text[:200]),
    }
    bare = call(joined, False)
    if bare != results["join_sentences"]:
        results["join_sentences bare"] = bare
    if {"mark", "quote", "break", "combining", "translit"} & set(line.tags):
        results.update(_direct_results(line))
    if "lang" not in line.tags or "convention" in line.tags:
        results.update(_script_results(text))
    results.update(_convention_results(line))
    results.update(_diacritic_results(line))
    return {name: value for name, value in results.items() if value != text}


def _script_results(text):
    return {name: call(getattr(scripts, name), text)
            for name in ("script_distribution", "script_runs", "base_direction")}


def _convention_results(line):
    """Every convention of the script of the line, Latin only for Chinese; no transition that needs an extra."""
    text, results = line.text, {}
    script = scriptconv.detect_script(text) or ""
    if script == "Latn" and line.lang != "zh":
        return results
    for convention in conventions.conventions_for(script):
        name = convention.id
        if (style := convention.detect(text)) is not None:
            results[f"{name} detect"] = call(conventions.detect, text, name)
            results[f"{name} detectable"] = [style, convention.detectable]
        if any(t.to == "none" for t in convention.transitions):
            results[f"{name} strip"] = call(conventions.strip, text, name)
            results[f"{name} method strip"] = call(convention.strip, text)
        for to in sorted({t.to for t in convention.transitions if not t.requires}):
            results[f"{name} restyle {to}"] = call(conventions.restyle, text, name, to)
            if to != "none":
                results[f"{name} apply {to}"] = call(conventions.apply, text, name, to)
                results[f"{name} method apply {to}"] = call(convention.apply, text, to)
    return results


def _diacritic_results(line):
    """``strip_diacritics`` for a language with a diacritizer family, and the graph edges."""
    if line.lang.split("-")[0] not in ("ar", "he", "ru", "uk", "mk", "pt", "bg"):
        return {}
    results = {"strip_diacritics": call(diacritics.strip_diacritics, line.text, line.lang)}
    if line.lang.startswith("ar"):
        graph = ConversionGraph()
        diacritics.register(graph)
        results["graph diacritize"] = call(graph.convert, line.text, "text", "text-diacritized",
                                           lang=line.lang, diacritizer_model="differential")
        results["graph strip"] = call(graph.convert, line.text, "text-diacritized", "text", lang=line.lang)
    return results


def _direct_results(line):
    """The calls that a consumer makes on a backend, with no frontend."""
    results = {}
    for keep in (False, True):
        for name, backend in (("graphemes", GraphemePhonemizer()), ("stub", CapitalStub())):
            backend.keep_punctuation = keep
            results[f"{name} to_list {int(keep)}"] = call(backend.phonemize_to_list, line.text, line.lang)
    results["graphemes plus"] = call(GraphemePhonemizer(stress_notation="plus").phonemize_string,
                                      line.text, line.lang)
    results["stub phonemize"] = call(CapitalStub().phonemize, line.text, line.lang)
    return results


def pure_records(lines):
    for line in lines:
        yield {"type": "text", "line": line.number, "lang": line.lang, "result": text_results(line)}
        if any(tag.startswith("notation:") for tag in line.tags):
            yield {"type": "notation", "line": line.number, "result": notation_results(line)}
    yield {"type": "representation ids", "result": {
        "Alphabet": [member.value for member in Alphabet],
        "REPRESENTATIONS": call(lambda: [[key, value] for key, value in scriptconv.REPRESENTATIONS.items()])}}
    yield {"type": "tables", "result": {
        "can_convert": [f"{a.value}>{b.value}" for a in notation.Notation for b in notation.Notation
                        if scriptconv.can_convert(a, b)],
        "NOTATION_INFO": call(lambda: scriptconv.NOTATION_INFO), **_api_results(),
        "chunk_word": call(Stages, chunk="word"),
        "languages": _lang_results(sorted({line.lang for line in lines}))}}


def _lang_results(langs):
    return {lang: [call(BasePhonemizer.match_lang, lang, ["en-US", "pt-PT", "ar", "zh-CN", "fr-FR"]),
                   call(scriptconv.lang_to_script, lang)] for lang in langs}


def _api_results():
    """The convention calls that fail, and every script code through ``script_to_langs``."""
    codes = sorted(scripts.SCRIPT_REGISTRY) + ["Zzzz"]
    return {
        "conventions_for": {code: [c.id for c in conventions.conventions_for(code)] for code in codes},
        "script_to_langs": {code: call(scripts.script_to_langs, code) for code in codes},
        "errors": [call(conventions.restyle, "a", "nope", "none"),
                   call(conventions.restyle, "a", "tashkeel", "bogus"),
                   call(conventions.restyle, "a", "tashkeel", "marked"),
                   call(conventions.restyle, "a", "jamo-form", "none"),
                   call(conventions.strip, "a", "jamo-form"),
                   call(conventions.apply, "a", "kashida"),
                   call(conventions.apply, "ni3", "pinyin-tone"),
                   call(conventions.restyle, "ni3", "pinyin-tone", "mark", frm="number"),
                   call(conventions.restyle, "ni3", "pinyin-tone", "mark", frm="mark")]}


def readings_records(lines):
    """The functions that read an installed dictionary."""
    for line in lines:
        if line.lang == "zh":
            yield {"type": "readings", "line": line.number, "result": {
                "to_pinyin": call(scriptconv.to_pinyin, line.text),
                "to_bopomofo": call(scriptconv.to_bopomofo, line.text)}}
