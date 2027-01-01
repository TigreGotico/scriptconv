"""The records of the frontend, one backend at a time."""
import dataclasses
import json

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend, spoken_normalizer
from scriptconv.graph import ConversionGraph
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer, get_phonemizer_class
from scriptconv.phonemizers.base import GraphemePhonemizer, UnicodeCodepointPhonemizer
from scriptconv.version import VERSION_STR

from differential.common import call, plain
from differential.stubs import (BoundedStub, CapitalStub, HookStub, OwnedStub, WholeBoundedStub,
                                WholeStub)


COMBOS = [(chunk, keep) for chunk in Chunk for keep in (False, True)]


_DIACRITIZER = Stages(diacritizer_model="differential")


def _casing(text):
    return text.replace("o", "oo")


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


def registry_backend(name):
    """The backend, its languages and its config arguments for a registry id."""
    if name in ENVIRONMENT:
        alphabet, langs = ENVIRONMENT[name]
    else:
        supported = get_phonemizer_class(Phonemizer(name)).SUPPORTED_ALPHABETS
        alphabet = "ipa" if supported is None or Alphabet.IPA in supported else supported[0].value
        langs = None
    return (lambda: get_phonemizer(Phonemizer(name), Alphabet(alphabet)), langs,
            lambda: {"alphabet": Alphabet(alphabet), "stages": Stages(diacritize=False)})


def _frontend_result(frontend, text, chunk):
    stages = Stages(chunk=chunk)
    segments = call(lambda: list(frontend.segments(text, stages)))
    joined = call(lambda: list(frontend.segments(text, stages, join_sentences=True)))
    lazy = call(lambda: list(frontend.phonemize_lazy(text, stages)))
    prepared = call(frontend.prepare, text, stages)
    phonemes = [s.get("phonemes", []) for s in segments] if isinstance(segments, list) else None
    result = {"segments": segments}
    if joined != segments:
        result["joined"] = joined
    if lazy != phonemes:
        result["lazy"] = lazy
    if prepared != text:
        result["prepare"] = prepared
    if chunk == Chunk.NONE:
        flat = call(frontend.phonemize_flat, text, stages)
        if phonemes is None or len(phonemes) != 1 or flat != phonemes[0]:
            result["flat"] = flat
    return result


def identity_of(source, *lang):
    """The identity of a frontend, or of a backend for *lang*, with the scriptconv version masked."""
    identity = source.identity(*lang)
    if identity.revision is not None:
        identity = dataclasses.replace(identity, revision=identity.revision.replace(
            f"scriptconv=={VERSION_STR}", "scriptconv==<version>"))
    if identity.version == VERSION_STR:
        identity = dataclasses.replace(identity, version="<version>")
    return identity


def _extras(frontend, text):
    """The frontend paths that one line per backend is enough for.

    A result is left out where it repeats the one it is compared with: ``with_backend`` with
    ``flat``, ``graph`` with ``phonemize``, the default diacritizer identity with ``identity``
    and the two ``say_as`` with *text*.
    """
    graph = ConversionGraph()
    frontend.register(graph)
    diacritized = frontend.with_backend(frontend.backend)
    diacritized.config = dataclasses.replace(frontend.config, stages=Stages(diacritize=True, lang="en-US"))
    results = {"identity": call(identity_of, frontend),
               "identity_differs_from": call(lambda: list(frontend.identity().differs_from(
                   frontend.backend.identity("en-US")))),
               "flat": call(frontend.phonemize_flat, text),
               "phonemize": call(frontend.phonemize, text),
               "from_config": call(lambda: TextFrontend(dataclasses.replace(
                   frontend.config, phonemizer=Phonemizer.GRAPHEMES)).phonemize_flat(text)),
               "word_break": call(frontend.backend.word_break)}
    repeats = (("identity_default_diacritizer", call(identity_of, diacritized), results["identity"]),
               ("graph", call(lambda: list(graph.convert(text, "text", frontend.config.alphabet.value))),
                results["phonemize"]),
               ("with_backend", call(frontend.with_backend(frontend.backend).phonemize_flat, text),
                results["flat"]),
               ("say_as", call(frontend.say_as, text, "characters"), text),
               ("say_as_lang", call(frontend.say_as, text, "cardinal", lang="pt-PT"), text))
    results.update({name: value for name, value, same in repeats if value != same})
    return results


def selected(name, line, combo, names):
    """Whether a pinned backend reads *line* with *combo*.

    A line tagged ``lang`` goes through one backend at one chunk size and flag, and
    both turn with the line number. A line tagged ``long`` goes through every backend
    at one chunk size and flag, which turn with the backend. Every other line gets the
    full product, but for ``unicode``, which differs from ``graphemes`` only in the symbols
    and gets the sentence and the ``none`` size.
    """
    if name == "unicode" and "long" not in line.tags and "lang" not in line.tags:
        return combo in ((Chunk.SENTENCE, False), (Chunk.NONE, True))
    if "long" in line.tags:
        return combo == COMBOS[(line.number + names.index(name)) % len(COMBOS)]
    if "lang" not in line.tags:
        return True
    turn = line.number % len(names)
    return name == names[turn] and combo == COMBOS[(line.number // len(names)) % len(COMBOS)]


def backend_records(name, factory, make_config, lines, combos_of):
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
