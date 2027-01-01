"""One call for each parameter and each side of a branch of the public functions that the rest leaves out."""
import contextlib
import dataclasses
import sys

from differential.common import call
from differential.standins import CALLS
from differential.stubs import (
    BoundedStub,
    CapitalStub,
    ConstantStub,
    DeclaredStub,
    EmptyStub,
    FarDeclaredStub,
    HookStub,
    LoggedWholeStub,
    MixedStub,
    NoSegmentsStub,
    OrderStub,
    OwnedStub,
    PartBoundedStub,
    ResolvingStub,
    SplitStub,
    StressStub,
    TrailingStub,
    UnderscoreStub,
    UnreadBoundedStub,
    UnreadStub,
    WholeStub,
    WordBreakStub,
)
from scriptconv import conventions, diacritics, notation, scripts
from scriptconv.frontend import FrontendConfig, Stages, TextFrontend, spoken_normalizer
from scriptconv.graph import DEFAULT_GRAPH
from scriptconv.phonemizers import Alphabet, Phonemizer, Segment, UnreadRun
from scriptconv.phonemizers.base import (
    BasePhonemizer,
    FrontendError,
    GraphemePhonemizer,
    MissingLanguageError,
    ModelUnavailableError,
    PhonemizerIdentity,
    StageError,
    UnreadTextError,
    UnsupportedLanguageError,
    clause_breaks,
    join_sentences,
    letter_runs_outside,
    require_engine,
    split_clauses,
)
from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY

_ARABIC = "كتب الولد درسا."
_BLOCKS = ("[[ab]]); go", "[[ab]]) ; go.", "[[ab]] \"Go\" now.", "[[ab]] ’tis.", "Say [[ab]]... then.",
           "One.\n\n[[ab]]\n\nTwo.", "a [[b]] [[c]] d.", "[[ab]]", "Dr. [[ab]]", "x [[ab]]; [[cd]], y?",
           "Go! [[ab]]! No.", "well-[[ab]] x [[cd]]-known", "[[ab]] % x", "[[a:]]. b", "x, [[ab]]", "y. [[ab]] .")


def _logged(function, *args, **kwargs):
    """The result, and every call of a stand-in that it made."""
    CALLS.clear()
    result = call(function, *args, **kwargs)
    return [result, list(CALLS)]


def _listed(function, *args, **kwargs):
    return call(lambda: list(function(*args, **kwargs)))


def _tag(text, lang):
    return f"{lang} {text}"


@contextlib.contextmanager
def _without(*modules):
    """Each module of *modules* cannot be imported."""
    saved = {name: sys.modules[name] for name in modules}
    sys.modules.update(dict.fromkeys(modules))
    try:
        yield
    finally:
        sys.modules.update(saved)


def _stand_in_arguments():
    """What the frontend hands to the normaliser and the diacritizer."""
    results = {}
    for name, backend in (("mapped", CapitalStub), ("unmapped", HookStub), ("owned", OwnedStub)):
        frontend = TextFrontend(FrontendConfig("en-US", normalizer=spoken_normalizer()), backend())
        results[name] = [_logged(frontend.phonemize_flat, "Yes 5$, no."),
                         _logged(frontend.say_as, "12", "date", "dmy", "2", "pt-PT"),
                         _logged(frontend.say_as, "12", "date", lang="ar")]
    other = TextFrontend(FrontendConfig("en-US", normalizer=_tag), CapitalStub())
    results["another normaliser"] = [call(other.say_as, "1", "date"), call(other.phonemize_flat, "5$ ok")]
    for label, own in (("default", Stages()), ("own", Stages(diacritizer_model="own-model"))):
        frontend = TextFrontend(FrontendConfig("ar", stages=own), CapitalStub())
        results[f"diacritizer {label}"] = [
            _logged(frontend.phonemize_flat, _ARABIC), _logged(frontend.prepare, _ARABIC, Stages()),
            _logged(frontend.phonemize_flat, _ARABIC, Stages(diacritizer_model="call-model"))]
    for waqf in (None, False, True):
        results[f"diacritize waqf {waqf}"] = _logged(diacritics.diacritize, _ARABIC, "ar", "waqf-model", waqf)
    results["diacritize names"] = [_logged(diacritics.diacritize, _ARABIC, "ar", **{key: f"{key}-name"})
                                   for key in ("model", "phonikud_model")]
    yield "stand-in arguments", results


@contextlib.contextmanager
def _factories():
    """The registry builds a stub of this module for four ids."""
    names = {Phonemizer.ARBTOK: "ArbtokFactory", Phonemizer.EUSKAPHONE: "EuskaphoneFactory",
             Phonemizer.MIRANDESE: "MirandeseFactory", Phonemizer.ESPEAK: "EspeakFactory"}
    saved = {member: PHONEMIZER_REGISTRY[member] for member in names}
    PHONEMIZER_REGISTRY.update({member: ("differential.stubs", name, None) for member, name in names.items()})
    try:
        yield
    finally:
        PHONEMIZER_REGISTRY.update(saved)


def _built(**config):
    def build():
        backend = TextFrontend(FrontendConfig(**config)).backend
        return [type(backend).__name__, backend.model, backend.alphabet, backend.keep_punctuation]
    return call(build)


def _factory():
    with _factories():
        yield "factory", [
            _built(lang="ar"), _built(lang="eu"), _built(lang="mwl", model="a-model"),
            _built(lang="eu", phonemizer_lang="ar"), _built(lang="ar", phonemizer_lang="eu", model="m2"),
            _built(lang="en-US", phonemizer=Phonemizer.ESPEAK, model="m3", keep_punctuation=True),
            _built(lang="en-US", phonemizer=Phonemizer.ESPEAK, alphabet=Alphabet.ARPA),
            _built(lang="ar", model="")]


def _blocks():
    for name, factory in (("stub-owned", OwnedStub), ("stub-bounded", BoundedStub), ("unread", UnreadStub),
                          ("stub-whole", WholeStub)):
        for keep in (False, True):
            frontend = TextFrontend(FrontendConfig("en-US", keep_punctuation=keep), factory())
            yield f"blocks {name} {int(keep)}", [
                [_listed(frontend.segments, text, Stages(chunk=chunk)) for chunk in ("clause", "paragraph")]
                for text in _BLOCKS]


def _frontend_edges():
    limit = TextFrontend(FrontendConfig("en-US"), LoggedWholeStub())
    for paragraphs in (60, 90, 200):
        limit.phonemize_flat("\n\n".join(["One two three."] * paragraphs))
    yield "default whole text limit", limit.backend.log
    strict = TextFrontend(FrontendConfig("en-US", strict=True), EmptyStub())
    lax = TextFrontend(FrontendConfig("en-US"), EmptyStub())
    yield "nothing read", [call(frontend.phonemize_flat, text) for frontend in (strict, lax)
                           for text in ("123", "abc", "!?", " ")]
    mixed = TextFrontend(FrontendConfig("en-US"), MixedStub())
    yield "mixed segments", [_listed(mixed.segments, text, None, joined)
                             for text in ("one, two.", "one, two", "") for joined in (False, True)]
    spaced = TextFrontend(FrontendConfig("en-US", stages=Stages(diacritize=True)), WholeStub())
    yield "blank text", [_listed(frontend.segments, text, Stages(chunk=chunk))
                         for frontend in (spaced, TextFrontend(FrontendConfig("en-US"), CapitalStub()))
                         for text in ("", "  ", "\n\n", "a\n\n  \n\nb", "... \n\n b") for chunk in ("paragraph", "none")]
    capital = FrontendConfig("en-US", normalizer=spoken_normalizer())
    with _without("text2spoken"):
        frontend = TextFrontend(capital, CapitalStub())
        yield "no normalize extra", [call(frontend.phonemize_flat, "5$ ok"), call(frontend.say_as, "1", "date"),
                                     call(lambda: frontend.identity().revision)]
    with _without("quebra_frases"):
        yield "no sentence splitter", [call(TextFrontend(FrontendConfig("en-US"), CapitalStub()).phonemize_flat, "a"),
                                       call(CapitalStub().phonemize_to_list, "a", "en-US"),
                                       call(BasePhonemizer.chunk_text, "a")]


def _chunk_text():
    texts = ("abc", "abc)", "abc?", "One: two; three... four|five", "sim;não, x.y", "a ..b", "", " ", "x;y:z")
    yield "chunk_text", [[call(BasePhonemizer.chunk_text, text, **extra)
                          for extra in ({}, {"sentences": [text]}, {"delimiters": [",", ".."]},
                                        {"delimiters": [";"]}, {"delimiters": []})] for text in texts]


def _base_edges():
    stressed = "за\u0301мок."
    stub = StressStub()
    yield "stress keyword", [call(stub.phonemize_string, stressed, lang="uk"),
                             call(stub.phonemize_string, text=stressed, lang="ru"),
                             call(stub.phonemize_to_list, stressed, lang="uk"),
                             call(stub.phonemize, stressed, lang="en-US"),
                             call(stub.phonemize_string, "", "uk")]
    plain = CapitalStub()
    yield "empty and single", [
        [call(plain.phonemize, text, "en-US"), call(plain.phonemize_to_list, text, "en-US"),
         _listed(plain.phonemize_lazy, text, "en-US"), _listed(plain.phonemize_segments, text, "en-US")]
        for text in ("", "  One.  ", " ... ", "One. Two.")]
    yield "base defaults", [
        call(BasePhonemizer.phonemize_string, plain, "a", "en-US"), call(plain.unread, "Ω", "en-US"),
        call(plain.continues_sentence, "Dr.", "x", "en-US"), call(plain.word_break),
        call(plain.mark_symbols, "?"), call(plain.hooks, "en-US"),
        call(plain.with_hooks(lambda lang: {"tag": lang}).hooks, "pt-PT"), call(plain.hooks, "pt-PT"),
        _listed(NoSegmentsStub().phonemize_segments, "a", "en-US")]
    yield "identity edges", [
        call(lambda: OrderStub().identity("en-US").revision), call(lambda: ResolvingStub().identity("en-US")),
        call(lambda: TextFrontend(FrontendConfig("en-US", stages=Stages(lang="gsw")), CapitalStub()).identity().lang),
        call(lambda: TextFrontend(FrontendConfig("en-US", stages=Stages(lang="arz")), CapitalStub()).identity()),
        call(lambda: TextFrontend(FrontendConfig("ar"), ResolvingStub()).identity().lang)]
    base = PhonemizerIdentity("b", "d", "1", "en", "r", 1)
    yield "differs", [call(base.differs_from, PhonemizerIdentity(*other)) for other in (
        ("b", "d", "1", "en", "r", 1), ("c", "d", "2", "en", "s", 2), ("b", "e", "1", "pt", None, None))]
    mixed = "abc Ωμέ\u0301γ, мир x\u0301 日"
    yield "letter runs", [call(letter_runs_outside, text, scripts_, **extra)
                          for text in (mixed, "", "ok", "Ω") for scripts_ in (("Latn",), ("Grek", "Cyrl"))
                          for extra in ({}, {"reason": "normalizer"})]
    yield "require_engine", [call(lambda args=args: require_engine(*args).__name__) for args in (
        ("json", "Label", "extra"), ("differential_absent", "Label", "extra"),
        ("differential_absent", "Label", "extra", "package-name"))]
    errors = UnreadTextError("message", ("a", "b"))
    yield "errors", [[str(errors), errors.unread, UnreadTextError("only").unread],
                     call(lambda: Segment(("a",))), call(UnreadRun, "a", 0, 1, "backend")]
    yield "subclass check", call(lambda: type("Bad", (BasePhonemizer,),
                                              {"phonemize_string": staticmethod(len)}).__name__)
    words = [["a", ",", " "], ["b", "."], [], ["c"]]
    yield "join_sentences", [call(join_sentences, words, keep) for keep in (True, False)]
    yield "clauses", [[call(clause_breaks, text), call(split_clauses, text)]
                      for text in ("a,b; c: d.", "x... y… z?!", "», «.", "1,5 e 2.", "")]
    yield "punctuation", [call(BasePhonemizer.remove_punctuation, text) for text in (
        "e\u0301--x", "a --- b", "x\u0301— —y", "end.Start e.g i.e.", 'said("yes")and', "COVID-19 Lisboa–Porto",
        "16:30 10,4 sim,não Sim!Não", "don’t rock'n", "--a--", "a‐b")]
    yield "graphemes plus lang", [call(GraphemePhonemizer(stress_notation="plus", normalizer=_tag).phonemize,
                                       stressed, lang) for lang in ("ru", "en-US")]


def _notation_edges():
    converters = [name for name in notation.__all__
                  if "_to_" in name and callable(getattr(notation, name, None))]
    # the order of the converter lists is the order in which the graph gets its edges
    yield "graph edges", [[edge.src, edge.dst, edge.lossless, edge.cost] for edge in DEFAULT_GRAPH.edges]
    yield "converter errors", {name: [call(getattr(notation, name), "§ a\t§", errors=errors)
                                      for errors in ("pass", "replace", "strict", "ignore", "bogus")]
                               for name in converters}
    yield "arpa edges", [
        call(notation.arpa_to_ipa, "HH\tAH0\nL\r\nOW2  AY9 QQ1", **extra)
        for extra in ({}, {"stress": True}, {"errors": "replace", "stress": True})] + [
        call(notation.ipa_to_arpa, text, **extra)
        for text in ("ˈ ", "a ˈ", "ɑˈ", "ˈm̩", "ˌ\tɑ", "ɑ̃ʰ", "§\u2009ˈɑˌiɫ̩", "")
        for extra in ({}, {"errors": "strict"}, {"errors": "pass"}, {"errors": "ignore"},
                      {"unknown": "<u>"}, {"stress": True}, {"stress": True, "errors": "strict"},
                      {"errors": "replace", "unknown": ""})]
    yield "x-sampa edges", [call(notation.ipa_to_xsampa, text) for text in (
        "ŋ\u030a a\u030a a\u0325\u030a ɡ̊", "a\u030d x\u035c", "_\\", "n̥̍", "tʰ͡sʼ", "˥˩")] + [
        call(notation.xsampa_to_ipa, text) for text in ("_j\\ a_1 _` t` r\\`", "_?\\ <HTH>", "a_6")]
    yield "halabi edges", [call(notation.halabi_to_ipa, tokens, **extra)
                           for tokens in ("b_dbl__dbl_ a_dbl_ _sil__+__eos__pad_ < . §", ["_dbl_"], ["<", "QQ"], "")
                           for extra in ({}, {"errors": "ignore"}, {"errors": "replace"})] + [
        call(notation.iqra_halabi_to_ipa, "bb\ta §", errors=errors) for errors in ("pass", "replace", "ignore")]
    yield "convert edges", [
        call(notation.convert, " a ", "ipa", "ipa"), call(notation.convert, "§", "ipa", "arpa", errors="strict"),
        call(notation.convert, "§", "ipa", "x-sampa", "strict"), call(notation.convert, "§", "arpa", "lexique", "replace"),
        call(notation.convert, "a", "ipa", "buckwalter"), call(notation.convert, "a", "nope", "ipa"),
        call(notation.convert, "a", "ipa", "nope"), call(notation.convert, "a", notation.Notation.IPA, "arpa"),
        _listed(notation.convert_batch, ["a\r\n", "", "\n", "§ \n"], "ipa", "arpa"),
        call(notation.can_convert, notation.Notation.IPA, "ipa")]
    yield "looks_like_ipa", [call(notation.looks_like_ipa, f"t{char}s") for char in
                             "\u0250\u02ff\u0363\u036f\u1d00\u1dbf\u0303\u0329\u032a\u0325\u030a\u0361\u035c"
                             "\u024f\u0300\u1dc0a"]
    yield "unknown symbol", call(lambda: [(e.symbol, e.position, e.notation, str(e)) for e in
                                          [notation.UnknownSymbolError("x", 3, "arpa")]])


def _convention_edges():
    texts = ("room 101 ni", "gou3 liu2 gui4 lve4 nv3 er5 Xi1'an1 a0 r5", "gǒu liú guì lǜ", "ni3", "ㅎㅏ 한",
             "مَـرحبا", "שָׁ֖לוֹם", "わたし は 行く。", "")
    results = []
    for text in texts:
        for name, convention in conventions.CONVENTION_REGISTRY.items():
            results.append([call(convention.detect, text), call(conventions.strip, text, name),
                            *[call(conventions.restyle, text, name, to) for to in ("none", "mark", "number",
                              "compatibility", "conjoining") if to in convention.styles]])
    yield "conventions", results
    yield "script labels", [call(scripts.script_to_langs, code) for code in ("Latn", "Cyrl", "")]


def _empty_diacritizer():
    frontend = TextFrontend(FrontendConfig("ar"), ConstantStub())
    yield "empty diacritizer", [_logged(frontend.phonemize, "abc", Stages(diacritizer_model="empty")),
                                frontend.backend.log]


def _dataclasses():
    """Whether an instance of each public dataclass has a hash, and whether it takes an assignment."""
    instances = (Stages(), FrontendConfig("en-US"), PhonemizerIdentity("b", "d", "1", "en", "r", 1),
                 UnreadRun("a", 0, 1, "backend"), Segment(("a",)), dataclasses.replace(next(iter(
                     notation.NOTATION_INFO.values()))))
    results = {}
    for instance in instances:
        name = dataclasses.fields(instance)[0].name
        results[type(instance).__name__] = [call(lambda instance=instance: hash(instance) is not None),
                                            call(setattr, instance, name, getattr(instance, name))]
    yield "dataclasses", results


def _rare_paths():
    """Short texts that take the branches of the frontend which ordinary text does not take."""
    blank = FrontendConfig("en-US", normalizer=lambda text, lang: "  ")
    cases = ((OwnedStub, "[[ab]]\n\n\";-", "clause", True), (MixedStub, "'", "clause", True),
             (MixedStub, "\u00bb[[ab]],", "none", True), (MixedStub, "[[ab]]\u00ab,", "clause", False),
             (WordBreakStub, ".:|[[a_]] ", "none", False), (UnreadBoundedStub, "\u03a9 [[ab]]; x", "clause", False),
             (UnreadBoundedStub, "\u03a9. [[ab]]) go", "sentence", False), (TrailingStub, "one two", "sentence", False),
             (TrailingStub, "one two", "clause", True), (SplitStub, "go. x", "clause", False),
             (PartBoundedStub, "one [[x]] two", "sentence", False))
    yield "rare paths", [_listed(TextFrontend(FrontendConfig("en-US"), factory()).segments, text,
                                 Stages(chunk=chunk), joined) for factory, text, chunk, joined in cases] + [
        _listed(TextFrontend(blank, TrailingStub()).segments, "ab"),
        call(TextFrontend(FrontendConfig("en-US"), CapitalStub()).phonemize, "One. Two.", Stages(chunk="none"))]
    declared = DeclaredStub()
    yield "near declarations", [[call(declared.reads_clause_mark, tag), call(declared.reads_stress_mark, tag)]
                                for tag in ("de-DE", "de-CH", "gsw", "nl")]
    greek = ("\u03b1\u0301;\u03b2 \u03b3;", "\u03c4\u03b9; \u03bd\u03b1;")
    yield "greek marks", [[_listed(GraphemePhonemizer().phonemize_segments, text, tag),
                           call(TextFrontend(FrontendConfig(tag), CapitalStub()).phonemize_flat, text)]
                          for text in greek for tag in ("el", "EL-GR", "El_cy")]
    yield "notation extras", [
        call(notation.halabi_to_ipa, "? ! a", errors="strict"), call(notation.ipa_to_arpa, "\u02c8 \u0251", errors="strict"),
        call(notation.ipa_to_xsampa, "t\u0361h a\u035c\u02b0"),
        _listed(notation.convert_batch, ["a\r\n", "\r\n", "a\r"], "ipa", "x-sampa"),
        [dataclasses.asdict(info) for info in notation.NOTATION_INFO.values()],
        call(lambda: dataclasses.asdict(notation.NotationInfo(notation.Notation.ARPA, True, False, False, "r")))]


def _error_contracts():
    """What a caller can catch, and what an error and a class rule hold beside the message."""
    errors = (FrontendError, UnsupportedLanguageError, StageError, UnreadTextError, ModelUnavailableError,
              MissingLanguageError)
    yield "error bases", {error.__name__: [base.__name__ for base in error.__mro__[1:]] for error in errors}
    causes = []
    for module in ("differential_absent", "differential_absent.sub"):
        try:
            require_engine(module, "Label", "extra")
        except ImportError as e:
            causes.append([str(e), type(e.__cause__).__name__])
    yield "engine causes", causes
    yield "error values", [type(UnreadTextError("message", ["a"]).unread).__name__,
                           type(GraphemePhonemizer.replace_chars).__name__]
    yield "joiner breaks", [call(split_clauses, text) for text in ("ab\u200c,cd", "ab\u200d;cd")]


def _grapheme_list(text, lang, keep):
    backend = GraphemePhonemizer()
    backend.keep_punctuation = keep
    return "".join(backend.phonemize_to_list(text, lang))


def _mark_edges():
    """One input for each mark, table entry and bound that the texts of the other probes do not reach."""
    # a relative and an empty module name fail the import with an error that is no ImportError
    yield "engine other errors", [call(require_engine, name, "Label", "extra") for name in (".relative", "")]
    yield "differs without revision", call(PhonemizerIdentity("b", "d", "1", "en").differs_from,
                                           PhonemizerIdentity("b", "d", "2", "en"))
    yield "letter runs digits", call(letter_runs_outside, "ab 12 cd", ("Latn",))
    yield "colon pause", call(_grapheme_list, "one:", "en-US", True)
    yield "rare marks", [call(BasePhonemizer.remove_punctuation, text) for text in (
        "ab\u061bcd", "a\uff0db", "a\u2e3bb", "a\u201eb", "\u0301-b")]
    yield "closing quotes", call(split_clauses, "a. \u00bb \u00bb \u00bb")
    yield "underscore start", call(UnderscoreStub().phonemize_to_list, "one._ two", "en-US")

    def kept_mapping():
        mapping = {";": ","}
        backend = GraphemePhonemizer(replace_chars=mapping)
        mapping[";"] = "X"
        return backend.phonemize_string("a;b", "en-US")

    yield "replace_chars copy", call(kept_mapping)
    yield "gre question mark", [call(_grapheme_list, "\u03c4\u03b9;\u03bd\u03b1\u03b9", "gre", keep)
                                for keep in (False, True)] + [
        call(GraphemePhonemizer().phonemize, "\u03c4\u03b9; \u03bd\u03b1\u03b9", "gre")]
    yield "declared at distance 10", call(FarDeclaredStub().reads_clause_mark, "arz")


API_PROBES = (_mark_edges, _error_contracts, _empty_diacritizer, _dataclasses, _rare_paths, _stand_in_arguments, _factory, _blocks, _frontend_edges, _chunk_text, _base_edges,
              _notation_edges, _convention_edges)
