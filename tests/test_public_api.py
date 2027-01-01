"""The public API: the names of each ``__all__``, and the signature of each function and class among them.

A function and a class pin ``inspect.signature`` as text. An enum pins its members, a dataclass its fields
with their defaults, and an exception without a constructor of its own its base classes. Any other object
(a registry, a constant, a type alias) pins ``None``: its name only.
"""
import dataclasses
import enum
import importlib
import inspect

import pytest

# Python 3.14 prints ``Optional[X]`` as ``X | None``, so these signatures are pinned without annotations:
# parameter names, kinds and defaults.
UNANNOTATED = {"BasePhonemizer", "GraphemePhonemizer", "TextFrontend"}

CORE = {
    "CONVENTION_REGISTRY": None,
    "Convention": [
        ("id", "required"),
        ("name", "required"),
        ("scripts", "required"),
        ("system", "required"),
        ("styles", "required"),
        ("default_style", "required"),
        ("ranges", "required"),
        ("reference", "required"),
        ("transitions", "()"),
        ("detector", "None"),
    ],
    "ConversionGraph": "(edges: 'Optional[List[Edge]]' = None)",
    "DEFAULT_GRAPH": None,
    "Edge": [
        ("src", "required"),
        ("dst", "required"),
        ("fn", "required"),
        ("lossless", "False"),
        ("requires", "None"),
        ("cost", "-1.0"),
    ],
    "NOTATION_INFO": None,
    "Notation": [
        ("ARABIC", "arabic"),
        ("ARPA", "arpa"),
        ("BUCKWALTER", "buckwalter"),
        ("COTOVIA", "cotovia"),
        ("HALABI", "halabi"),
        ("IPA", "ipa"),
        ("KIRSHENBAUM", "kirshenbaum"),
        ("LEXIQUE", "lexique"),
        ("MISAKI", "misaki"),
        ("RFE", "rfe"),
        ("XSAMPA", "x-sampa"),
    ],
    "NotationInfo": [
        ("notation", "required"),
        ("lossless_to_ipa", "required"),
        ("lossless_from_ipa", "required"),
        ("token_separated", "required"),
        ("reference", "required"),
    ],
    "REPRESENTATIONS": None,
    "Representation": [
        ("id", "required"),
        ("kind", "required"),
        ("script", "None"),
        ("system", "None"),
        ("reference", "''"),
    ],
    "SCRIPT_REGISTRY": None,
    "Script": [
        ("iso15924", "required"),
        ("name", "required"),
        ("direction", "required"),
        ("char_ranges", "required"),
        ("script_type", "'other'"),
    ],
    "Transition": [
        ("frm", "required"),
        ("to", "required"),
        ("fn", "required"),
        ("lossless", "False"),
        ("requires", "None"),
    ],
    "UnknownSymbolError": "(symbol: 'str', position: 'int', notation: 'str')",
    "apply": "(text: 'str', convention_id: 'str', style: 'Optional[str]' = None) -> 'str'",
    "arabic_to_buckwalter": "(arabic: 'str', errors: 'str' = 'pass') -> 'str'",
    "arpa_to_ipa": "(arpa_sequence: 'str', errors: 'str' = 'pass', stress: 'bool' = False, table: 'Optional[Mapping[str, str]]' = None) -> 'str'",
    "base_direction": "(text: 'str') -> 'str'",
    "buckwalter_to_arabic": "(bw: 'str', errors: 'str' = 'pass') -> 'str'",
    "can_convert": "(src: 'str | Notation', dst: 'str | Notation') -> 'bool'",
    "cangjie_code": "(char: 'str') -> 'Optional[str]'",
    "char_script": "(ch: 'str') -> 'Optional[str]'",
    "conventions_for": "(script: 'str') -> 'List[Convention]'",
    "convert": "(text: 'str', src: 'str | Notation', dst: 'str | Notation', errors: 'str' = 'pass') -> 'str'",
    "convert_batch": "(lines: 'Iterable[str]', src: 'str | Notation', dst: 'str | Notation') -> 'Generator[str, None, None]'",
    "cotovia_to_ipa": "(cotovia: 'str', errors: 'str' = 'pass') -> 'str'",
    "decompose_hangul": "(text: 'str', form: 'str' = 'compatibility', drop_silent_initial: 'bool' = False) -> 'str'",
    "detect_convention": "(text: 'str', convention_id: 'str') -> 'Optional[str]'",
    "detect_script": "(text: 'str') -> 'Optional[str]'",
    "halabi_to_ipa": "(halabi: 'str | list[str]', errors: 'str' = 'pass') -> 'str'",
    "hira_to_kana": "(text: 'str') -> 'str'",
    "ipa_to_arpa": "(ipa_string: 'str', unknown: 'str' = '?', errors: 'str' = 'replace', stress: 'bool' = False) -> 'str'",
    "ipa_to_cotovia": "(ipa: 'str', errors: 'str' = 'pass') -> 'str'",
    "ipa_to_kirshenbaum": "(ipa: 'str', errors: 'str' = 'pass') -> 'str'",
    "ipa_to_lexique": "(ipa: 'str', errors: 'str' = 'pass') -> 'str'",
    "ipa_to_rfe": "(ipa: 'str', errors: 'str' = 'pass') -> 'str'",
    "ipa_to_xsampa": "(ipa: 'str', errors: 'str' = 'pass') -> 'str'",
    "kana_to_hira": "(text: 'str') -> 'str'",
    "kirshenbaum_to_ipa": "(kirshenbaum: 'str', errors: 'str' = 'pass') -> 'str'",
    "lang_to_script": "(lang: 'str') -> 'Optional[str]'",
    "lexique_to_ipa": "(lexique: 'str', errors: 'str' = 'pass') -> 'str'",
    "looks_like_ipa": "(text: 'str') -> 'bool'",
    "normalize_script_tag": "(label: 'str') -> 'Optional[str]'",
    "restyle": "(text: 'str', convention_id: 'str', to: 'str', frm: 'Optional[str]' = None) -> 'str'",
    "rfe_to_ipa": "(rfe: 'str', errors: 'str' = 'pass') -> 'str'",
    "script_distribution": "(text: 'str') -> 'dict[str, int]'",
    "script_runs": "(text: 'str') -> 'list[tuple[Optional[str], str]]'",
    "script_to_langs": "(code: 'str') -> 'list[str]'",
    "strip": "(text: 'str', convention_id: 'str') -> 'str'",
    "to_bopomofo": "(text: 'str') -> 'str'",
    "to_cangjie": "(text: 'str', sep: 'str' = ' ') -> 'str'",
    "to_pinyin": "(text: 'str', tone: 'str' = 'mark') -> 'str'",
    "xsampa_to_ipa": "(xsampa: 'str', errors: 'str' = 'pass') -> 'str'",
}

PHONEMIZERS = {
    "Alphabet": [
        ("AFRICA_G2P", "africa_g2p"),
        ("ARPA", "arpa"),
        ("BOPOMOFO", "bopomofo"),
        ("BUCKWALTER", "buckwalter"),
        ("CANGJIE", "cangjie"),
        ("COTOVIA", "cotovia"),
        ("ERAAB", "eraab"),
        ("GRAPHEMES", "graphemes"),
        ("HALABI", "halabi"),
        ("HANGUL", "hangul"),
        ("HANZI", "hanzi"),
        ("HEPBURN", "hepburn"),
        ("HIRA", "hira"),
        ("IPA", "ipa"),
        ("KANA", "kana"),
        ("KUNREI", "kunrei"),
        ("MISAKI", "misaki"),
        ("NIHON", "nihon"),
        ("PINYIN", "pinyin"),
        ("RFE", "rfe"),
        ("SAMPA", "sampa"),
        ("UNICODE", "unicode"),
        ("VOSK", "vosk"),
        ("XSAMPA", "x-sampa"),
    ],
    "BasePhonemizer": "(alphabet=<Alphabet.UNICODE: 'unicode'>, normalizer=None)",
    "FrontendError": 'exception(ValueError)',
    "GraphemePhonemizer": "(alphabet=<Alphabet.UNICODE: 'unicode'>, normalizer=None, stress_notation='acute', *, lowercase=None, in_word_chars=None, replace_chars=None, drop_chars=None)",
    "LANG_DEFAULTS": None,
    "MissingLanguageError": 'exception(ValueError)',
    "ModelUnavailableError": 'exception(FrontendError)',
    "PHONEMIZER_REGISTRY": None,
    "PHONEMIZER_SINCE": None,
    "PhonemizedChunks": None,
    "Phonemizer": [
        ("AFRICA_G2P", "africa_g2p"),
        ("AHOTTS", "ahotts"),
        ("ARBTOK", "arbtok"),
        ("BARRANQUENHO", "barranquenho"),
        ("BYT5", "byt5"),
        ("CHARSIU", "charsiu"),
        ("COTOVIA", "cotovia"),
        ("CUTLET", "cutlet"),
        ("DEEPPHONEMIZER", "deepphonemizer"),
        ("DIZIONE", "dizione"),
        ("EPITRAN", "epitran"),
        ("ESPEAK", "espeak"),
        ("ESPEAK_LT_ACCENT", "espeak_lt_accent"),
        ("EUSKAPHONE", "euskaphone"),
        ("F5TTS_CHAR", "f5tts_char"),
        ("F5TTS_PINYIN", "f5tts_pinyin"),
        ("G2PC", "g2pc"),
        ("G2PEN", "g2pen"),
        ("G2PFA", "g2pfa"),
        ("G2PK", "g2pk"),
        ("G2PM", "g2pm"),
        ("G2PW", "g2pw"),
        ("GHANA_G2P", "ghana_g2p"),
        ("GORUUT", "goruut"),
        ("GRAPHEMES", "graphemes"),
        ("GRUUT", "gruut"),
        ("HALABI", "halabi"),
        ("HEBREW_IPA", "hebrew_ipa"),
        ("IQRA", "iqra"),
        ("JIEBA", "jieba"),
        ("KOG2PK", "kog2p"),
        ("KOLOKWA", "kolokwa"),
        ("LEOKANI", "leokani"),
        ("MANTOQ", "mantoq"),
        ("MATOUB_KAB", "matoub_kab"),
        ("MIRANDESE", "mwl_phonemizer"),
        ("MISAKI", "misaki"),
        ("MISAKI_EN", "misaki_en"),
        ("MISAKI_JA", "misaki_ja"),
        ("MISAKI_KO", "misaki_ko"),
        ("MISAKI_VI", "misaki_vi"),
        ("MISAKI_ZH", "misaki_zh"),
        ("NEMO_IPA", "nemo_ipa"),
        ("OPENJTALK", "openjtalk"),
        ("OPENJTALK_PROSODY", "openjtalk_prosody"),
        ("OPENPHONEMIZER", "openphonemizer"),
        ("ORTHOGRAPHY2IPA", "orthography2ipa"),
        ("PAWP", "pawp"),
        ("PHONETISAURUS", "phonetisaurus"),
        ("PHONIKUD", "phonikud"),
        ("PYKAKASI", "pykakasi"),
        ("PYPINYIN", "pypinyin"),
        ("SHAMI", "shami"),
        ("TINYVOCA_RU", "tinyvoca_ru"),
        ("TINY_VANYA", "tiny_vanya"),
        ("TLTK", "tltk"),
        ("TRANSPHONE", "transphone"),
        ("TUGAPHONE", "tugaphone"),
        ("UNICODE", "unicode"),
        ("VIPHONEME", "viphoneme"),
        ("VOSK", "vosk"),
        ("XPINYIN", "xpinyin"),
    ],
    "PhonemizerIdentity": [
        ("backend", "required"),
        ("distribution", "required"),
        ("version", "required"),
        ("lang", "required"),
        ("revision", "None"),
        ("frontend", "None"),
    ],
    "RawPhonemizedChunks": None,
    "Segment": [
        ("phonemes", "required"),
        ("mark", "None"),
        ("ends_sentence", "True"),
        ("streams", "factory dict"),
        ("ends_paragraph", "False"),
        ("bounded", "False"),
        ("text", "None"),
        ("unread", "()"),
    ],
    "StageError": 'exception(FrontendError)',
    "TextChunks": None,
    "UnicodeCodepointPhonemizer": "(form: Literal['NFC', 'NFD', 'NFKC', 'NFKD'] = 'NFD')",
    "UnreadRun": [
        ("text", "required"),
        ("start", "required"),
        ("end", "required"),
        ("reason", "required"),
    ],
    "UnreadTextError": '(message: str, unread: Tuple[str, ...] = ())',
    "UnsupportedLanguageError": 'exception(FrontendError)',
    "get_phonemizer": "(phonemizer: 'Phonemizer', alphabet: 'Alphabet' = <Alphabet.IPA: 'ipa'>, model: 'Optional[str]' = None, **kwargs)",
    "get_phonemizer_class": "(phonemizer: 'Phonemizer')",
    "phonemize": "(text: 'str', lang: 'str', alphabet: 'Alphabet' = <Alphabet.IPA: 'ipa'>, override: 'Optional[Phonemizer]' = None, model: 'Optional[str]' = None, **kwargs) -> 'str'",
    "phonemizer_for_lang": "(lang: 'str', alphabet: 'Alphabet' = <Alphabet.IPA: 'ipa'>, override: 'Optional[Phonemizer]' = None, model: 'Optional[str]' = None, **kwargs)",
    "register": "(graph) -> 'None'",
}

FRONTEND = {
    "Chunk": [
        ("CLAUSE", "clause"),
        ("NONE", "none"),
        ("PARAGRAPH", "paragraph"),
        ("SENTENCE", "sentence"),
    ],
    "FRONTEND_VERSION": None,
    "FrontendConfig": [
        ("lang", "required"),
        ("phonemizer", "None"),
        ("alphabet", "<Alphabet.IPA: 'ipa'>"),
        ("model", "None"),
        ("stages", "Stages(normalize=None, diacritize=None, diacritizer_model=None, lang=None, casing=None, chunk=None)"),
        ("normalizer", "None"),
        ("phonemizer_lang", "None"),
        ("keep_punctuation", "False"),
        ("strict", "False"),
        ("whole_text_limit", "1750"),
    ],
    "Stages": [
        ("normalize", "None"),
        ("diacritize", "None"),
        ("diacritizer_model", "None"),
        ("lang", "None"),
        ("casing", "None"),
        ("chunk", "None"),
    ],
    "TextFrontend": '(config, backend=None)',
    "WHOLE_TEXT_LIMIT": None,
    "spoken_normalizer": '() -> Callable[[str, str], str]',
}

PUBLIC_API = {"scriptconv": CORE, "scriptconv.frontend": FRONTEND, "scriptconv.phonemizers": PHONEMIZERS}


def describe(name, obj):
    if not (inspect.isclass(obj) or inspect.isfunction(obj)):
        return None
    if inspect.isclass(obj) and issubclass(obj, enum.Enum):
        return sorted((member.name, member.value) for member in obj.__members__.values())
    if dataclasses.is_dataclass(obj):
        return [(f.name, _default(f)) for f in dataclasses.fields(obj)]
    if inspect.isclass(obj) and issubclass(obj, BaseException) and "__init__" not in vars(obj):
        return "exception(%s)" % ", ".join(base.__name__ for base in obj.__bases__)
    signature = inspect.signature(obj)
    if name in UNANNOTATED:
        signature = signature.replace(
            parameters=[p.replace(annotation=p.empty) for p in signature.parameters.values()],
            return_annotation=signature.empty)
    return str(signature)


def _default(field):
    if field.default_factory is not dataclasses.MISSING:
        return "factory " + field.default_factory.__name__
    if field.default is dataclasses.MISSING:
        return "required"
    return repr(field.default)


@pytest.mark.parametrize("module", sorted(PUBLIC_API))
def test_the_pinned_names_are_the_public_names(module):
    assert sorted(importlib.import_module(module).__all__) == sorted(PUBLIC_API[module])


@pytest.mark.parametrize("module, name",
                         [pytest.param(module, name, id=f"{module}.{name}")
                          for module, names in PUBLIC_API.items() for name in names])
def test_a_public_name_keeps_its_shape(module, name):
    obj = getattr(importlib.import_module(module), name)
    assert describe(name, obj) == PUBLIC_API[module][name]
