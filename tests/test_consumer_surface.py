"""Every scriptconv name that phoonnx imports exists, and the runtime ones return the values phoonnx reads."""
import importlib
import importlib.util

import pytest

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend
from scriptconv.graph import DEFAULT_GRAPH, ConversionGraph, Edge
from scriptconv.phonemizers import Alphabet, Phonemizer, get_phonemizer
from scriptconv.phonemizers._moved import MOVED
from scriptconv.phonemizers.base import (GraphemePhonemizer, PhonemizedChunks,
                                         PhonemizerIdentity, Segment,
                                         UnicodeCodepointPhonemizer)
from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY, get_phonemizer_class
from scriptconv.scripts import normalize_script_tag

# The (module, name) pairs that phoonnx imports from scriptconv: library code and tests, plus the
# attributes it reads through a module alias.
CONSUMER_IMPORTS = [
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
    ("scriptconv.phonemizers.ar", "ArbtokPhonemizer"),
    ("scriptconv.phonemizers.base", "BasePhonemizer"),
    ("scriptconv.phonemizers.base", "GraphemePhonemizer"),
    ("scriptconv.phonemizers.base", "PhonemizedChunks"),
    ("scriptconv.phonemizers.base", "PhonemizerIdentity"),
    ("scriptconv.phonemizers.base", "UnicodeCodepointPhonemizer"),
    ("scriptconv.phonemizers.dizione", "DizionePhonemizer"),
    ("scriptconv.phonemizers.en", "DeepPhonemizer"),
    ("scriptconv.phonemizers.en", "G2PEnPhonemizer"),
    ("scriptconv.phonemizers.en", "OpenPhonemizer"),
    ("scriptconv.phonemizers.en", "arpa_to_ipa_lookup"),
    ("scriptconv.phonemizers.enums", "Alphabet"),
    ("scriptconv.phonemizers.enums", "Phonemizer"),
    ("scriptconv.phonemizers.eu", "EuskaphonePhonemizer"),
    ("scriptconv.phonemizers.f5tts", "F5TTSPinyinPhonemizer"),
    ("scriptconv.phonemizers.mul", "ByT5Phonemizer"),
    ("scriptconv.phonemizers.mul", "CharsiuPhonemizer"),
    ("scriptconv.phonemizers.mul", "EpitranPhonemizer"),
    ("scriptconv.phonemizers.mul", "EspeakPhonemizer"),
    ("scriptconv.phonemizers.mul", "GoruutPhonemizer"),
    ("scriptconv.phonemizers.mul", "GruutPhonemizer"),
    ("scriptconv.phonemizers.mul", "_GRUUT"),
    ("scriptconv.phonemizers.mwl", "DIALECTS"),
    ("scriptconv.phonemizers.mwl", "MirandesePhonemizer"),
    ("scriptconv.phonemizers.o2ipa", "Orthography2IPAPhonemizer"),
    ("scriptconv.phonemizers.pt", "BarranquenhoPhonemizer"),
    ("scriptconv.phonemizers.registry", "PHONEMIZER_REGISTRY"),
    ("scriptconv.phonemizers.registry", "get_phonemizer_class"),
    ("scriptconv.phonemizers.shami", "SYMBOL_TO_ID"),
    ("scriptconv.phonemizers.shami", "ShamiPhonemizer"),
    ("scriptconv.phonemizers.shami", "TextFrontend"),
    ("scriptconv.phonemizers.shami", "sentence_tokenize"),
    ("scriptconv.scripts", "normalize_script_tag"),
]


@pytest.mark.parametrize("module, name", CONSUMER_IMPORTS)
def test_a_name_that_the_consumer_imports_exists(module, name):
    module_object = importlib.import_module(module)
    try:
        found = hasattr(module_object, name)
    except ImportError:
        # a deprecated name that moved to a sister package, which is not installed
        assert name in MOVED[module]
        return
    if not found:
        found = importlib.util.find_spec(f"{module}.{name}") is not None
    assert found, f"{module}.{name} is gone"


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
    with pytest.raises(ValueError, match="'chunk' is not one of|is not one of"):
        Stages(chunk="word")


def test_segments_carry_the_fields_phoonnx_reads(frontend):
    segments = list(frontend.segments("a b. c", Stages(), join_sentences=True))
    assert segments == [Segment(phonemes=("a", " ", "b", " ", "c"), mark=None, ends_sentence=True,
                                streams={}, ends_paragraph=True, bounded=False, text="a b. c")]
    assert segments[0].text == "a b. c"


def test_the_identity_names_the_backend(frontend):
    identity = frontend.identity()
    assert isinstance(identity, PhonemizerIdentity)
    assert (identity.backend, identity.distribution, identity.lang) == ("graphemes", "scriptconv", "en-US")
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
    assert isinstance(DEFAULT_GRAPH, ConversionGraph)
    assert Edge(src="x", dst="y", fn=lambda text, **kw: text).dst == "y"
    assert {(e.src, e.dst) for e in DEFAULT_GRAPH.edges} >= {("arpa", "ipa"), ("ipa", "arpa")}


def test_a_script_tag_is_normalised():
    assert normalize_script_tag("latn") == "Latn"
