"""Every scriptconv name that phoonnx imports exists, and the runtime ones return the values phoonnx reads."""
import importlib
import importlib.util
import warnings

import pytest

from scriptconv import frontend as frontend_module
from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend
from scriptconv.graph import DEFAULT_GRAPH, ConversionGraph, Edge
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
from scriptconv.phonemizers._moved import MOVED
from scriptconv.phonemizers.base import (BasePhonemizer, GraphemePhonemizer, PhonemizedChunks,
                                         PhonemizerIdentity, Segment,
                                         UnicodeCodepointPhonemizer)
from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY, get_phonemizer_class
from scriptconv.scripts import normalize_script_tag
from scriptconv.version import VERSION_STR

# The (module, name) pairs that phoonnx imports from scriptconv: library code and tests, plus the
# attributes it reads through a module alias.
CONSUMER_IMPORTS = [
    ("scriptconv.diacritics", "DEFAULT_DIACRITIZER_MODEL"),
    ("scriptconv.diacritics", "DIACRITIZED"),
    ("scriptconv.diacritics", "_DEFAULT_DIACRITIZER_MODEL"),
    ("scriptconv.diacritics", "diacritize"),
    ("scriptconv.frontend", "Chunk"),
    ("scriptconv.frontend", "FrontendConfig"),
    ("scriptconv.frontend", "Stages"),
    ("scriptconv.frontend", "TextFrontend"),
    ("scriptconv.frontend", "diacritize"),
    ("scriptconv.frontend", "spoken_normalizer"),
    ("scriptconv.graph", "ConversionGraph"),
    ("scriptconv.graph", "DEFAULT_GRAPH"),
    ("scriptconv.graph", "Edge"),
    ("scriptconv.notation", "_ARPA_TO_IPA"),
    ("scriptconv.notation", "arabic_to_buckwalter"),
    ("scriptconv.notation", "arpa_to_ipa"),
    ("scriptconv.notation", "buckwalter_to_arabic"),
    ("scriptconv.phonemizers", "GraphemePhonemizer"),
    ("scriptconv.phonemizers", "Phonemizer"),
    ("scriptconv.phonemizers", "en"),
    ("scriptconv.phonemizers", "get_phonemizer"),
    ("scriptconv.phonemizers", "shami"),
    ("scriptconv.phonemizers.ar", "Alphabet"),
    ("scriptconv.phonemizers.ar", "ArbtokPhonemizer"),
    ("scriptconv.phonemizers.ar", "BasePhonemizer"),
    ("scriptconv.phonemizers.base", "BasePhonemizer"),
    ("scriptconv.phonemizers.base", "GraphemePhonemizer"),
    ("scriptconv.phonemizers.base", "PhonemizedChunks"),
    ("scriptconv.phonemizers.base", "PhonemizerIdentity"),
    ("scriptconv.phonemizers.base", "UnicodeCodepointPhonemizer"),
    ("scriptconv.phonemizers.dizione", "DizionePhonemizer"),
    ("scriptconv.phonemizers.en", "Alphabet"),
    ("scriptconv.phonemizers.en", "BasePhonemizer"),
    ("scriptconv.phonemizers.en", "DeepPhonemizer"),
    ("scriptconv.phonemizers.en", "G2PEnPhonemizer"),
    ("scriptconv.phonemizers.en", "OpenPhonemizer"),
    ("scriptconv.phonemizers.en", "arpa_to_ipa_lookup"),
    ("scriptconv.phonemizers.enums", "Alphabet"),
    ("scriptconv.phonemizers.enums", "Phonemizer"),
    ("scriptconv.phonemizers.eu", "Alphabet"),
    ("scriptconv.phonemizers.eu", "BasePhonemizer"),
    ("scriptconv.phonemizers.eu", "EuskaphonePhonemizer"),
    ("scriptconv.phonemizers.f5tts", "F5TTSPinyinPhonemizer"),
    ("scriptconv.phonemizers.he", "Alphabet"),
    ("scriptconv.phonemizers.he", "BasePhonemizer"),
    ("scriptconv.phonemizers.ja", "Alphabet"),
    ("scriptconv.phonemizers.ja", "BasePhonemizer"),
    ("scriptconv.phonemizers.mul", "ByT5Phonemizer"),
    ("scriptconv.phonemizers.mul", "CharsiuPhonemizer"),
    ("scriptconv.phonemizers.mul", "EpitranPhonemizer"),
    ("scriptconv.phonemizers.mul", "EspeakPhonemizer"),
    ("scriptconv.phonemizers.mul", "GoruutPhonemizer"),
    ("scriptconv.phonemizers.mul", "GruutPhonemizer"),
    ("scriptconv.phonemizers.mul", "_GRUUT"),
    ("scriptconv.phonemizers.mwl", "Alphabet"),
    ("scriptconv.phonemizers.mwl", "BasePhonemizer"),
    ("scriptconv.phonemizers.mwl", "DIALECTS"),
    ("scriptconv.phonemizers.mwl", "MirandesePhonemizer"),
    ("scriptconv.phonemizers.o2ipa", "Alphabet"),
    ("scriptconv.phonemizers.o2ipa", "BasePhonemizer"),
    ("scriptconv.phonemizers.o2ipa", "Orthography2IPAPhonemizer"),
    ("scriptconv.phonemizers.pt", "Alphabet"),
    ("scriptconv.phonemizers.pt", "BarranquenhoPhonemizer"),
    ("scriptconv.phonemizers.pt", "BasePhonemizer"),
    ("scriptconv.phonemizers.registry", "PHONEMIZER_REGISTRY"),
    ("scriptconv.phonemizers.registry", "get_phonemizer_class"),
    ("scriptconv.phonemizers.shami", "Alphabet"),
    ("scriptconv.phonemizers.shami", "BasePhonemizer"),
    ("scriptconv.phonemizers.shami", "SYMBOL_TO_ID"),
    ("scriptconv.phonemizers.shami", "ShamiPhonemizer"),
    ("scriptconv.phonemizers.shami", "TextFrontend"),
    ("scriptconv.phonemizers.shami", "sentence_tokenize"),
    ("scriptconv.phonemizers.zh", "Alphabet"),
    ("scriptconv.phonemizers.zh", "BasePhonemizer"),
    ("scriptconv.scripts", "normalize_script_tag"),
]


SHARED_TYPES = {"Alphabet": Alphabet, "BasePhonemizer": BasePhonemizer}


@pytest.mark.parametrize("module, name", CONSUMER_IMPORTS)
def test_a_name_that_the_consumer_imports_exists(module, name):
    module_object = importlib.import_module(module)
    if name in MOVED.get(module, {}):
        # a deprecated name that the sister package now holds
        if importlib.util.find_spec(MOVED[module][name][0].partition(".")[0]) is None:
            pytest.skip(f"{name} comes from {MOVED[module][name][0]}, which is not installed")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            found = getattr(module_object, name)
        assert found.__module__ == MOVED[module][name][0]
        return
    found = (getattr(module_object, name) if hasattr(module_object, name)
             else importlib.import_module(f"{module}.{name}"))
    if name in SHARED_TYPES:
        assert found is SHARED_TYPES[name]


def test_the_list_is_sorted():
    assert CONSUMER_IMPORTS == sorted(CONSUMER_IMPORTS)


@pytest.fixture
def frontend():
    return TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES))


def test_the_frontend_phonemizes_to_chunks(frontend):
    chunks: PhonemizedChunks = frontend.phonemize("a b")
    assert chunks == [["a", " ", "b"]]
    assert frontend.phonemize_flat("a b. c") == ["a", " ", "b", " ", "c"]


def test_the_chunk_size_cuts_the_text(frontend):
    assert frontend.phonemize("a b. c", Stages(chunk=Chunk.SENTENCE)) == [["a", " ", "b", " ", "c"]]
    assert frontend.phonemize("a b. c", Stages(chunk="none")) == [["a", " ", "b", " ", "c"]]
    with pytest.raises(ValueError, match="is not one of"):
        Stages(chunk="word")


def test_segments_carry_the_fields_phoonnx_reads(frontend):
    segments = list(frontend.segments("a b. c", Stages(), join_sentences=True))
    assert segments == [Segment(phonemes=("a", " ", "b", " ", "c"), mark=None, ends_sentence=True,
                                streams={}, ends_paragraph=True, bounded=False, text="a b. c")]
    assert segments[0].text == "a b. c"


def test_the_identity_names_the_backend(frontend):
    identity = frontend.identity()
    assert identity == PhonemizerIdentity("graphemes", "scriptconv", VERSION_STR, "en-US", f"scriptconv=={VERSION_STR}",
                                          frontend_module.FRONTEND_VERSION)
    assert frontend.backend.identity("pt-PT").lang == "pt-PT"


def test_the_registry_returns_the_class_and_the_instance():
    assert get_phonemizer_class(Phonemizer.GRAPHEMES) is GraphemePhonemizer
    assert type(get_phonemizer(Phonemizer.GRAPHEMES)) is GraphemePhonemizer
    assert type(get_phonemizer(Phonemizer.UNICODE)) is UnicodeCodepointPhonemizer
    assert PHONEMIZER_REGISTRY[Phonemizer.GRAPHEMES] == ("scriptconv.phonemizers.base", "GraphemePhonemizer", None)


def test_the_enums_hold_the_wire_values():
    assert Phonemizer("graphemes") is Phonemizer.GRAPHEMES
    assert Alphabet("ipa") is Alphabet.IPA
    assert Alphabet.IPA.value == "ipa"


def test_the_graph_routes_between_representations():
    assert type(DEFAULT_GRAPH) is ConversionGraph
    assert Edge(src="x", dst="y", fn=lambda text, **kw: text).dst == "y"
    assert {(e.src, e.dst) for e in DEFAULT_GRAPH.edges} >= {("arpa", "ipa"), ("ipa", "arpa")}


def test_a_script_tag_is_normalised():
    assert normalize_script_tag("latn") == "Latn"


def test_the_diacritics_names():
    from scriptconv.diacritics import DEFAULT_DIACRITIZER_MODEL, DIACRITIZED, _DEFAULT_DIACRITIZER_MODEL, diacritize
    assert DIACRITIZED == "text-diacritized"
    assert DEFAULT_DIACRITIZER_MODEL == _DEFAULT_DIACRITIZER_MODEL == "rawi-ensemble"
    assert diacritize("Hello wörld", "en") == "Hello wörld"


def test_the_notation_converters():
    from scriptconv.notation import arabic_to_buckwalter, arpa_to_ipa, buckwalter_to_arabic
    assert arpa_to_ipa("HH AH0 L OW1") == "həloʊ"
    assert arabic_to_buckwalter("كتاب") == "ktAb"
    assert buckwalter_to_arabic("ktAb") == "كتاب"
    assert buckwalter_to_arabic(arabic_to_buckwalter("مدرسة")) == "مدرسة"


def test_the_shami_symbol_table():
    from scriptconv.phonemizers.shami import SYMBOL_TO_ID
    assert type(SYMBOL_TO_ID) is dict
    assert (SYMBOL_TO_ID["<pad>"], SYMBOL_TO_ID["<bos>"]) == (0, 1)
