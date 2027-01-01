"""Calls that the corpus product does not make: per-call stages, identity, direct backend calls.

Each probe is one record of type ``probe``, with the probe name as its backend.
"""
import dataclasses
import re
import sys

from differential.api_probes import API_PROBES
from differential.common import call
from differential.standins import fixed_versions
from differential.stubs import (
    BoundedStub,
    BreakStub,
    CapitalStub,
    DataStub,
    EngineDataStub,
    EngineStub,
    HookStub,
    MissingEngineStub,
    NearStub,
    OwnedStub,
    SisterStub,
    StressStub,
    SubGraphemeStub,
    TraceStub,
    UnreadStub,
    WholeBoundedStub,
    WholeStub,
)
from scriptconv.frontend import (
    Chunk,
    FrontendConfig,
    Stages,
    TextFrontend,
    spoken_normalizer,
)
from scriptconv.graph import ConversionGraph
from scriptconv.phonemizers import PHONEMIZER_REGISTRY, PHONEMIZER_SINCE, Alphabet
from scriptconv.phonemizers.base import (
    BasePhonemizer,
    GraphemePhonemizer,
    UnicodeCodepointPhonemizer,
)

_ARABIC = "كتب الولد درسا، ثم ذهب."
_TEXT = f"Dr. Lo pays 5%, goes. {_ARABIC} Ok?\n\nNo: yes."
_UNREAD = ("😀, 😀, ok, fine.", "ok, 😀, 😀.", "Ωμέγα; Ω, Ω, yes. Ω!", "Ω, Ω, Ω, ok? Ω, ok.", "5$ 😀, #, ok.", "5 $Ω ok. Ω$ no.")
_TAGS = (None, "", "und", "en-US", "en-IN", "gsw", "de-AT", "pt-BR", "pt", "es-MX", "arz", "fr")


def _tag(text, lang):
    return f"{lang} {text}"


def _tilde(text):
    return "~" + text


def _caret(text):
    return "^" + text


def _listed(function, *args, **kwargs):
    return call(lambda: list(function(*args, **kwargs)))


def _all_outputs(frontend, stages, text=_TEXT):
    """What one frontend gives for *text* with the per-call *stages*, by every entry point."""
    graph = ConversionGraph()
    frontend.register(graph)
    results = {"segments": _listed(frontend.segments, text, stages),
               "flat": call(frontend.phonemize_flat, text, stages),
               "prepare": call(frontend.prepare, text, stages)}
    graphed = _listed(graph.convert, text, "text", frontend.config.alphabet.value, stages=stages)
    segments = results["segments"]
    if not isinstance(segments, list) or graphed != [segment.get("phonemes", []) for segment in segments]:
        results["graph"] = graphed
    return results


_VARIANTS = {
    "none": None,
    "lang": Stages(lang="pt-PT"),
    "lang ar": Stages(lang="ar"),
    "no normalize": Stages(normalize=False),
    "normalize": Stages(normalize=True),
    "no diacritize": Stages(lang="ar", diacritize=False),
    "diacritize": Stages(diacritize=True, diacritizer_model="differential"),
    "casing": Stages(casing=_tilde),
    "casing clause": Stages(casing=_caret, chunk="clause"),
    "paragraph": Stages(chunk="paragraph", lang="en-GB"),
    "empty": Stages(),
    "model": Stages(lang="ar", diacritizer_model="other"),
}


def _stage_probes():
    """Every per-call field, on a frontend with its own values and on one that turns the stages off."""
    for name, factory in (("trace", TraceStub), ("stub-hooks", HookStub), ("stub-owned", OwnedStub),
                          ("stub-whole", WholeStub), ("stub-bounded", BoundedStub),
                          ("graphemes", GraphemePhonemizer)):
        for label, own in (("own", Stages(diacritizer_model="differential")),
                           ("off", Stages(diacritizer_model="differential", normalize=False,
                                          diacritize=False, casing=_caret, lang="en-US")),
                           ("sized", Stages(diacritizer_model="own", lang="pt-PT", chunk="clause")),
                           ("arabic", Stages(diacritizer_model="own", lang="ar", chunk="paragraph"))):
            frontend = TextFrontend(FrontendConfig("en-US", stages=own, normalizer=_tag), factory())
            yield f"stages {name} {label}", {variant: _all_outputs(frontend, stages)
                                             for variant, stages in _VARIANTS.items()}
    frontend = TextFrontend(FrontendConfig("en-US", normalizer=_tag, phonemizer_lang="lfn"), TraceStub())
    yield "phonemizer lang", {tag: call(frontend.phonemize_flat, "Yes, no.", Stages(lang=tag))
                              for tag in ("en-US", "EN_us", "en-GB", "pt-PT")}


def _reader_cache():
    """Two stages on one frontend, one call after the other and one lazy read inside the other."""
    first, second = Stages(casing=_tilde), Stages(casing=_caret)
    for name, factory in (("stub-hooks", HookStub), ("trace", TraceStub)):
        frontend = TextFrontend(FrontendConfig("en-US", normalizer=_tag), factory())
        calls = [call(frontend.phonemize_flat, "One. Two.", stages) for stages in (first, second, first, None, second)]
        a, b = frontend.phonemize_lazy("One. Two.", first), frontend.phonemize_lazy("Six. Ten.", second)
        yield f"reader cache {name}", [calls, [call(next, iterator) for iterator in (a, b, a, b)]]
        many = [Stages(casing=lambda text, n=n: f"{n}{text}") for n in range(40)]
        yield f"reader cache many {name}", [call(frontend.phonemize_flat, "ok", stages)
                                            for stages in many + many[:2]]


def _unread_and_whole():
    for name, factory in (("unread", UnreadStub), ("stub-owned", OwnedStub), ("stub-hooks", HookStub)):
        frontend = TextFrontend(FrontendConfig("en-US", normalizer=spoken_normalizer()), factory())
        yield f"unread {name}", {text: {chunk.value: _listed(frontend.segments, text, Stages(chunk=chunk))
                                        for chunk in Chunk} for text in _UNREAD}
    frontend = TextFrontend(FrontendConfig("ar", stages=Stages(diacritizer_model="differential")),
                            CapitalStub())
    yield "prepare tail", [call(frontend.prepare, f"{_ARABIC}\n\u2022", Stages(chunk=chunk)) for chunk in Chunk]
    text = "One, two. Three.\n\nFour, five. Six.\n\n" + _ARABIC
    for name, factory in (("stub-whole", WholeStub), ("stub-whole-bounded", WholeBoundedStub)):
        for limit in (None, 10, len(text)):
            frontend = TextFrontend(FrontendConfig("en-US", whole_text_limit=limit), factory())
            yield f"whole text {name} {limit}", _all_outputs(frontend, Stages(diacritize=True), text)


def _strict_and_say_as():
    saved = sys.modules["text2tashkeel"]
    sys.modules["text2tashkeel"] = None
    try:
        yield "strict without diacritizer", {
            f"{lang} {strict}": call(lambda lang=lang, strict=strict: type(TextFrontend(
                FrontendConfig(lang, strict=strict), CapitalStub())).__name__)
            for lang in ("ar", "en-US") for strict in (False, True)}
    finally:
        sys.modules["text2tashkeel"] = saved
    results = {}
    for name, config in (("spoken", FrontendConfig("en-US", normalizer=spoken_normalizer())),
                         ("strict", FrontendConfig("en-US", normalizer=spoken_normalizer(), strict=True)),
                         ("none", FrontendConfig("en-US"))):
        frontend = TextFrontend(config, CapitalStub())
        results[name] = [call(frontend.say_as, " 12 ", "date", format="dmy", detail="2"),
                         call(frontend.say_as, "12", "date", "y", lang="pt-PT"),
                         call(frontend.say_as, "\u00a7 1", "cardinal"), call(frontend.say_as, " ", "cardinal")]
    yield "say_as", results


def _caller_backend():
    """The backend that the caller hands in, after the frontend is built."""
    results = []
    for keep, strict in ((False, False), (True, False), (False, True), (True, True)):
        backend = CapitalStub()
        frontend = TextFrontend(FrontendConfig("en-US", keep_punctuation=keep, strict=strict), backend)
        results.append([backend.keep_punctuation, backend.strict, frontend.backend.keep_punctuation,
                        frontend.backend.strict, frontend.backend is backend])
    yield "caller backend", results


def _languages():
    yield "languages", {str(tag): {
        "get_lang": call(NearStub.get_lang, tag),
        "match_lang": call(NearStub.match_lang, tag, list(NearStub.SUPPORTED_LANGS)),
        "match_lang one": call(BasePhonemizer.match_lang, tag, "pt-PT"),
        "match_lang arabic": call(BasePhonemizer.match_lang, tag, ["ar", "de"]),
        "frontend": call(lambda tag=tag: TextFrontend(FrontendConfig(tag), NearStub()).phonemize_flat("ok")),
    } for tag in _TAGS}
    stressed = "за\u0301мок, мо\u0301ре. café"
    yield "stress marks", {tag: [call(backend.phonemize_string, stressed, tag),
                                 call(backend.phonemize_to_list, stressed, tag),
                                 call(backend.reads_stress_mark, tag)]
                           for backend in (StressStub(),) for tag in ("ru", "ru-RU", "uk", "be", "en-US")}


def _direct_calls():
    text = "Yes, no: maybe. Then; go!\nTwo  words."
    results = {}
    for keep in (False, True):
        for name, backend in (("normalizer", CapitalStub(normalizer=_tag)), ("bounded", BoundedStub()),
                              ("whole", WholeStub()), ("hooks", HookStub()), ("breaks", BreakStub()),
                              ("trace", TraceStub())):
            backend.keep_punctuation = keep
            results[f"{name} {int(keep)}"] = {
                "to_list": call(backend.phonemize_to_list, text, "en-US"),
                "phonemize": call(backend.phonemize, text, "en-US"),
                "lazy": _listed(backend.phonemize_lazy, text, "en-US"),
                "segments": _listed(backend.phonemize_segments, text, "en-US")}
        frontend = TextFrontend(FrontendConfig("en-US", keep_punctuation=keep), BreakStub())
        results[f"breaks frontend {int(keep)}"] = _all_outputs(frontend, None, text)
    yield "direct", results
    yield "alphabet", {alphabet.value: [call(lambda alphabet=alphabet: BoundedStub(alphabet=alphabet).alphabet),
                                        call(lambda alphabet=alphabet: CapitalStub(alphabet=alphabet).alphabet)]
                       for alphabet in Alphabet}


class _Underscores(GraphemePhonemizer):
    whitespace_re = re.compile("_+")


def _grapheme_rules():
    text = 'Hel-lo; a:b <x> (y) "z" a__b  c-'
    rules = ({}, {"lowercase": False}, {"in_word_chars": ""}, {"in_word_chars": ":"},
             {"replace_chars": {"a": "@"}}, {"drop_chars": "l_"}, {"stress_notation": "none"},
             {"stress_notation": "sideways"})
    results = [call(lambda rule=rule: GraphemePhonemizer(**rule).phonemize_string(text, "en-US")) for rule in rules]
    results.append(call(_Underscores().phonemize_string, text, "en-US"))
    yield "grapheme rules", results
    yield "unicode forms", [call(UnicodeCodepointPhonemizer(form).phonemize_string, "é ﬁ ² Å", "en-US")
                            for form in ("NFC", "NFD", "NFKC", "NFKD")]


def _pulled(iterator, log):
    """Each item of *iterator* with the count of backend calls when it came."""
    return call(lambda: [[item, len(log)] for item in iterator])


def _lazy():
    text = "One, two. Three, four.\n\nFive. Six, seven."
    results = {}
    for keep in (False, True):
        backend = TraceStub()
        backend.keep_punctuation = keep
        results[f"backend {int(keep)}"] = [_pulled(backend.phonemize_lazy(text, "en-US"), backend.log),
                                           backend.log]
        for chunk in Chunk:
            backend = TraceStub()
            frontend = TextFrontend(FrontendConfig("en-US", keep_punctuation=keep), backend)
            stages = Stages(chunk=chunk)
            results[f"lazy {chunk.value} {int(keep)}"] = [
                _pulled(frontend.phonemize_lazy(text, stages), backend.log),
                _pulled(frontend.segments(text, stages, join_sentences=True), backend.log)]
    yield "backend calls", results


_IDENTITY_BACKENDS = (CapitalStub, SisterStub, EngineStub, DataStub, EngineDataStub, MissingEngineStub,
                      SubGraphemeStub, NearStub, StressStub)


def _identities():
    results = {}
    for factory in _IDENTITY_BACKENDS:
        results[factory.__name__] = [call(lambda factory=factory, tag=tag: factory().identity(tag))
                                     for tag in ("en-US", "gsw", "arz", "ru")]
    yield "identity backend", results
    stages = {"plain": Stages(), "diacritize": Stages(diacritize=True), "no normalize": Stages(normalize=False),
              "model": Stages(diacritize=True, diacritizer_model="differential"),
              "casing": Stages(casing=_tilde)}
    for absent in ((), ("text2tashkeel",)):
        with fixed_versions(absent):
            results = {}
            for lang in ("ar", "en-US", "ru", "pt-PT", "he"):
                for label, own in stages.items():
                    for name, normalizer in (("spoken", spoken_normalizer()), ("other", _tag), ("none", None)):
                        config = FrontendConfig(lang, stages=own, normalizer=normalizer,
                                                keep_punctuation=label == "plain")
                        results[f"{lang} {label} {name}"] = call(
                            lambda config=config: TextFrontend(config, CapitalStub()).identity())
        yield f"identity frontend absent={list(absent)}", results
    strict = TextFrontend(FrontendConfig("en-US", phonemizer_lang="gsw"), DataStub())
    yield "identity phonemizer lang", [call(strict.identity),
                                       call(lambda: strict.with_backend(EngineDataStub()).identity())]
    yield "identity differs", call(lambda: dataclasses.replace(
        SisterStub().identity("en-US"), version="0").differs_from(EngineStub().identity("ru")))


def _registry_table():
    yield "registry table", [[[member.value, *row] for member, row in PHONEMIZER_REGISTRY.items()],
                             sorted([member.value, since] for member, since in PHONEMIZER_SINCE.items())]


def probe_records():
    for probes in (_stage_probes, _reader_cache, _unread_and_whole, _strict_and_say_as, _caller_backend,
                   _languages, _direct_calls, _grapheme_rules, _lazy, _identities, _registry_table,
                   *API_PROBES):
        for name, result in probes():
            yield {"type": "probe", "backend": name, "result": result}
