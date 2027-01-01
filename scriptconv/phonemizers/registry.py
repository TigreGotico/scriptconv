"""Phonemizer registry: backend lookup, construction, per-language defaults.

Each :class:`~scriptconv.phonemizers.enums.Phonemizer` member has one row, and
:data:`PHONEMIZER_REGISTRY` and ``PHONEMIZER_SINCE`` come from the rows. Classes import lazily, and a missing backing
package, scriptconv-copyleft and scriptconv-nonfree included, raises
:class:`ImportError` naming the extra to install.

A language default is eligible only when it can emit the requested alphabet:
Cotovía emits its own notation, so it is the Galician default only for that
notation. ``override=`` always wins, and espeak is the last resort.
"""
from __future__ import annotations

import importlib
from typing import Dict, NamedTuple, Optional, Tuple

from scriptconv.phonemizers.base import _primary_subtag
from scriptconv.phonemizers.enums import Alphabet, Phonemizer

__all__ = ["PHONEMIZER_REGISTRY", "LANG_DEFAULTS", "get_phonemizer",
           "get_phonemizer_class", "phonemizer_for_lang"]

COPYLEFT = "scriptconv_copyleft.phonemizers"
NONFREE = "scriptconv_nonfree.phonemizers"

_P = Phonemizer
_BASE = "scriptconv.phonemizers"


class _Backend(NamedTuple):
    member: Phonemizer
    module: str
    cls: str
    package: str
    extra: Optional[str]
    since: str  # the first release on PyPI that holds the member


_BACKENDS: Tuple[_Backend, ...] = (
    _Backend(_P.UNICODE, "base", "UnicodeCodepointPhonemizer", _BASE, None, "0.0.3a12"),
    _Backend(_P.GRAPHEMES, "base", "GraphemePhonemizer", _BASE, None, "0.0.3a12"),
    _Backend(_P.ESPEAK, "mul", "EspeakPhonemizer", COPYLEFT, "espeak", "0.0.3a12"),
    _Backend(_P.ESPEAK_LT_ACCENT, "lt", "EspeakLithuanianAccentPhonemizer", COPYLEFT, "espeak", "0.0.4a140"),
    _Backend(_P.PAWP, "pawp", "PawpPhonemizer", COPYLEFT, "espeak", "0.0.4a193"),
    _Backend(_P.TINY_VANYA, "tiny_vanya", "TinyVanyaPhonemizer", COPYLEFT, "espeak", "0.0.4a198"),
    _Backend(_P.GRUUT, "mul", "GruutPhonemizer", _BASE, "gruut", "0.0.3a12"),
    _Backend(_P.GORUUT, "mul", "GoruutPhonemizer", _BASE, "goruut", "0.0.3a12"),
    _Backend(_P.EPITRAN, "mul", "EpitranPhonemizer", _BASE, "epitran", "0.0.3a12"),
    _Backend(_P.TRANSPHONE, "mul", "TransphonePhonemizer", COPYLEFT, "transphone", "0.0.3a12"),
    _Backend(_P.PHONETISAURUS, "mul", "PhonetisaurusPhonemizer", _BASE, "phonetisaurus", "0.0.4a31"),
    _Backend(_P.BYT5, "mul", "ByT5Phonemizer", _BASE, "byt5", "0.0.3a12"),
    _Backend(_P.CHARSIU, "mul", "CharsiuPhonemizer", _BASE, "byt5", "0.0.3a12"),
    _Backend(_P.MISAKI, "mul", "MisakiPhonemizer", COPYLEFT, "misaki", "0.0.3a12"),
    _Backend(_P.MISAKI_EN, "mul", "MisakiEnPhonemizer", COPYLEFT, "misaki", "0.0.3a12"),
    _Backend(_P.MISAKI_JA, "mul", "MisakiJaPhonemizer", COPYLEFT, "misaki", "0.0.3a12"),
    _Backend(_P.MISAKI_ZH, "mul", "MisakiZhPhonemizer", COPYLEFT, "misaki", "0.0.3a12"),
    _Backend(_P.MISAKI_KO, "mul", "MisakiKoPhonemizer", COPYLEFT, "misaki", "0.0.3a12"),
    _Backend(_P.MISAKI_VI, "mul", "MisakiViPhonemizer", COPYLEFT, "misaki", "0.0.3a12"),
    _Backend(_P.DEEPPHONEMIZER, "en", "DeepPhonemizer", _BASE, "en-phonemizers", "0.0.3a12"),
    _Backend(_P.OPENPHONEMIZER, "en", "OpenPhonemizer", _BASE, "en-phonemizers", "0.0.3a12"),
    _Backend(_P.G2PEN, "en", "G2PEnPhonemizer", _BASE, "en-phonemizers", "0.0.3a12"),
    _Backend(_P.DIZIONE, "dizione", "DizionePhonemizer", _BASE, "en-phonemizers", "0.0.4a99"),
    _Backend(_P.LEOKANI, "leokani", "LeokaniPhonemizer", _BASE, "en-phonemizers", "0.0.4a136"),
    _Backend(_P.NEMO_IPA, "nemo_ipa", "NemoIpaPhonemizer", _BASE, "en-phonemizers", "0.0.4a151"),
    _Backend(_P.KOLOKWA, "lir", "KolokwaPhonemizer", _BASE, "lir", "0.0.4a137"),
    _Backend(_P.TUGAPHONE, "pt", "TugaphonePhonemizer", _BASE, "pt-phonemizers", "0.0.3a12"),
    _Backend(_P.BARRANQUENHO, "pt", "BarranquenhoPhonemizer", _BASE, "o2i", "0.0.3a12"),
    _Backend(_P.MIRANDESE, "mwl", "MirandesePhonemizer", _BASE, "o2i", "0.0.3a12"),
    _Backend(_P.COTOVIA, "gl", "CotoviaPhonemizer", COPYLEFT, "gl", "0.0.3a12"),
    _Backend(_P.AHOTTS, "eu", "AhoTTSPhonemizer", COPYLEFT, "eu", "0.0.3a12"),
    _Backend(_P.EUSKAPHONE, "eu", "EuskaphonePhonemizer", _BASE, "eu", "0.0.3a12"),
    _Backend(_P.PHONIKUD, "he", "PhonikudPhonemizer", _BASE, "he", "0.0.3a12"),
    _Backend(_P.HEBREW_IPA, "he", "HebrewIPAPhonemizer", COPYLEFT, "he", "0.0.4a142"),
    _Backend(_P.TLTK, "th", "TLTKPhonemizer", COPYLEFT, "th", "0.0.4a142"),
    _Backend(_P.G2PFA, "fa", "PersianPhonemizer", COPYLEFT, "fa", "0.0.3a12"),
    _Backend(_P.VIPHONEME, "vi", "VIPhonemePhonemizer", NONFREE, "vi", "0.0.3a12"),
    _Backend(_P.ORTHOGRAPHY2IPA, "o2ipa", "Orthography2IPAPhonemizer", _BASE, "o2i", "0.0.3a12"),
    _Backend(_P.AFRICA_G2P, "africa", "AfricaG2PPhonemizer", NONFREE, "africa", "0.0.4a14"),
    _Backend(_P.MATOUB_KAB, "ber", "MatoubKabylePhonemizer", _BASE, None, "0.0.4a32"),
    _Backend(_P.GHANA_G2P, "ghana", "GhanaG2PPhonemizer", NONFREE, "ghana", "0.0.4a30"),
    _Backend(_P.OPENJTALK, "ja", "OpenJTalkPhonemizer", _BASE, "ja-phonemizers", "0.0.3a12"),
    _Backend(_P.CUTLET, "ja", "CutletPhonemizer", _BASE, "ja-phonemizers", "0.0.3a12"),
    _Backend(_P.PYKAKASI, "ja", "PyKakasiPhonemizer", COPYLEFT, "ja-phonemizers", "0.0.3a12"),
    _Backend(_P.OPENJTALK_PROSODY, "ja_prosody", "OpenJTalkProsodyPhonemizer", COPYLEFT, "ja-phonemizers", "0.0.4a142"),
    _Backend(_P.G2PK, "ko", "G2PKPhonemizer", COPYLEFT, "ko", "0.0.3a12"),
    _Backend(_P.KOG2PK, "ko", "KoG2PPhonemizer", COPYLEFT, "ko", "0.0.3a12"),
    _Backend(_P.JIEBA, "zh", "JiebaPhonemizer", _BASE, "zh-phonemizers", "0.0.3a12"),
    _Backend(_P.F5TTS_CHAR, "f5tts", "F5TTSCharPhonemizer", _BASE, None, "0.0.4a110"),
    _Backend(_P.F5TTS_PINYIN, "f5tts", "F5TTSPinyinPhonemizer", _BASE, "zh-phonemizers", "0.0.4a110"),
    _Backend(_P.G2PC, "zh", "G2pCPhonemizer", _BASE, "zh-phonemizers", "0.0.3a12"),
    _Backend(_P.G2PM, "zh", "G2pMPhonemizer", _BASE, "zh-phonemizers", "0.0.3a12"),
    _Backend(_P.G2PW, "g2pw", "G2PWPhonemizer", _BASE, "zh-phonemizers", "0.0.4a103"),
    _Backend(_P.PYPINYIN, "zh", "PypinyinPhonemizer", _BASE, "zh-phonemizers", "0.0.3a12"),
    _Backend(_P.XPINYIN, "zh", "XpinyinPhonemizer", _BASE, "zh-phonemizers", "0.0.3a12"),
    _Backend(_P.MANTOQ, "ar", "MantoqPhonemizer", NONFREE, "ar-phonemizers", "0.0.3a12"),
    _Backend(_P.HALABI, "ar", "HalabiPhonemizer", NONFREE, "ar-phonemizers", "0.0.4a19"),
    _Backend(_P.IQRA, "ar", "IqraPhonemizer", NONFREE, "ar-phonemizers", "0.0.4a19"),
    _Backend(_P.ARBTOK, "ar", "ArbtokPhonemizer", _BASE, "ar-phonemizers", "0.0.3a12"),
    _Backend(_P.SHAMI, "shami", "ShamiPhonemizer", _BASE, "shami", "0.0.3a12"),
    _Backend(_P.VOSK, "ru", "VoskPhonemizer", _BASE, "phonemizers", "0.0.4a10"),
    _Backend(_P.TINYVOCA_RU, "tinyvoca_ru", "TinyVocaRuPhonemizer", _BASE, "stress", "0.0.4a197"),
)

# member -> (module, class, extra)
PHONEMIZER_REGISTRY: Dict[Phonemizer, Tuple[str, str, Optional[str]]] = {
    row.member: (f"{row.package}.{row.module}", row.cls, row.extra) for row in _BACKENDS}

PHONEMIZER_SINCE: Dict[Phonemizer, str] = {row.member: row.since for row in _BACKENDS}


def get_phonemizer_class(phonemizer: Phonemizer):
    """The class of a registry member, imported on first use.

    Raises:
        ImportError: If the backing package is missing; the message names the extra to install.
    """
    module, cls_name, extra = PHONEMIZER_REGISTRY[Phonemizer(phonemizer)]
    try:
        return getattr(importlib.import_module(module), cls_name)
    except ImportError as e:
        hint = f"`pip install scriptconv[{extra}]`" if extra else str(e)
        raise ImportError(
            f"phonemizer {Phonemizer(phonemizer).value!r} needs a missing "
            f"backing package — install with {hint}") from e


def get_phonemizer(phonemizer: Phonemizer,
                   alphabet: Alphabet = Alphabet.IPA,
                   model: Optional[str] = None,
                   **kwargs):
    """An instance of the *phonemizer* backend.

    *model* goes to the constructor's ``model``, ``engine`` or ``register``
    parameter, and *alphabet* to its ``alphabet`` parameter, when it has one.
    A non-empty *model* raises ValueError when the constructor has none of
    those parameters. Other *kwargs* go to the constructor, except
    ``normalizer=``, ``keep_punctuation=`` and ``pause_at_all_marks=``, which are
    set on the instance.
    """
    phonemizer = Phonemizer(phonemizer)
    cls = get_phonemizer_class(phonemizer)
    normalizer = kwargs.pop("normalizer", None)
    keep_punctuation = kwargs.pop("keep_punctuation", None)
    pause_at_all_marks = kwargs.pop("pause_at_all_marks", None)
    if phonemizer in (_P.BYT5, _P.CHARSIU, _P.DEEPPHONEMIZER):
        inst = cls(model, **kwargs)
    else:
        import inspect
        params = inspect.signature(cls.__init__).parameters
        if "alphabet" in params:
            kwargs.setdefault("alphabet", alphabet)
        if model is not None:
            for name in ("model", "engine", "register"):
                if name in params:
                    kwargs.setdefault(name, model)
                    break
            else:
                # Voice configs use an empty string for "no model".
                if model:
                    raise ValueError(
                        f"phonemizer {phonemizer.value!r} cannot take model={model!r}: "
                        f"{cls.__name__} has no model, engine or register parameter")
        inst = cls(**kwargs)
    if normalizer is not None:
        inst.normalizer = normalizer
    if keep_punctuation is not None:
        inst.keep_punctuation = keep_punctuation
    if pause_at_all_marks is not None:
        inst.pause_at_all_marks = pause_at_all_marks
    return inst


# The alphabets a language default can emit; a backend not listed emits IPA.
_EMITS: Dict[Phonemizer, Tuple[Alphabet, ...]] = {
    _P.COTOVIA: (Alphabet.COTOVIA,),
    _P.VOSK: (Alphabet.VOSK,),
}

# language -> candidate backends in order; the first that emits the requested alphabet wins
LANG_DEFAULTS: Dict[str, Tuple[Phonemizer, ...]] = {
    "ar": (_P.ARBTOK,),
    "eu": (_P.EUSKAPHONE,),
    "mwl": (_P.MIRANDESE,),
    "pt": (_P.TUGAPHONE,),
    "he": (_P.PHONIKUD,),
    "lir": (_P.KOLOKWA,),
    "gl": (_P.COTOVIA, _P.ORTHOGRAPHY2IPA, _P.ESPEAK),
    "ru": (_P.VOSK, _P.ORTHOGRAPHY2IPA, _P.ESPEAK),
}

# Languages whose entry is exhaustive: Arabic never falls through to orthography2ipa or espeak.
_NO_GENERIC_FALLBACK = {"ar"}


def _o2i_supports(lang: str) -> bool:
    """True when orthography2ipa is installed and has a spec for *lang*."""
    try:
        from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer
        Orthography2IPAPhonemizer.get_lang(lang)
        return True
    except (ImportError, ValueError):
        return False


def phonemizer_for_lang(lang: str, alphabet: Alphabet = Alphabet.IPA,
                        override: Optional[Phonemizer] = None,
                        model: Optional[str] = None, **kwargs):
    """The default phonemizer for *lang*.

    The first of: *override*; the first :data:`LANG_DEFAULTS` candidate that
    emits *alphabet*; orthography2ipa when it supports *lang* and *alphabet*
    is IPA; espeak. Arabic never leaves its :data:`LANG_DEFAULTS` entry.

    Raises:
        ValueError: If no candidate of an exhaustive entry emits *alphabet*.
    """
    if override is not None:
        return get_phonemizer(override, alphabet, model, **kwargs)
    key = _primary_subtag(lang)
    explicit = LANG_DEFAULTS.get(key, ())
    for candidate in explicit:
        if alphabet in _EMITS.get(candidate, (Alphabet.IPA,)):
            return get_phonemizer(candidate, alphabet, model, **kwargs)
    if key in _NO_GENERIC_FALLBACK:
        raise ValueError(
            f"no eligible phonemizer for {lang!r} with alphabet "
            f"{alphabet.value!r}: the explicit chain "
            f"{[c.value for c in explicit]} is exhaustive for this language")
    if alphabet == Alphabet.IPA and _o2i_supports(lang):
        return get_phonemizer(_P.ORTHOGRAPHY2IPA, alphabet, model, **kwargs)
    return get_phonemizer(_P.ESPEAK, alphabet, model, **kwargs)


def phonemize(text: str, lang: str, alphabet: Alphabet = Alphabet.IPA,
              override: Optional[Phonemizer] = None,
              model: Optional[str] = None, **kwargs) -> str:
    """``phonemizer_for_lang(...).phonemize_string(text, lang)``.

    Each call builds a new backend; keep one from :func:`phonemizer_for_lang` to phonemize repeatedly.
    """
    return phonemizer_for_lang(lang, alphabet, override, model,
                               **kwargs).phonemize_string(text, lang)


def register(graph) -> None:
    """Add the ``text -> ipa`` and ``text-diacritized -> ipa`` edges to *graph*.

    The edges phonemize with the default backend for the ``lang=`` context
    key, or the ``override=`` one, and take ``phonemizer_model=``. The
    :data:`scriptconv.graph.DEFAULT_GRAPH` holds no phonemizer edge.

    Usage::

        from scriptconv.graph import DEFAULT_GRAPH
        from scriptconv import phonemizers
        g = DEFAULT_GRAPH.extend(phonemizers.register)
        g.convert("bom dia", "text", "ipa", lang="pt")
    """
    from scriptconv.graph import Edge

    def _text_to_ipa(text: str, lang: str = "und",
                     override: Optional[Phonemizer] = None,
                     phonemizer_model: Optional[str] = None, **_):
        return phonemizer_for_lang(lang, Alphabet.IPA, override,
                                   phonemizer_model).phonemize_string(text, lang)

    graph.register(Edge("text", "ipa", _text_to_ipa, lossless=False))
    graph.register(Edge("text-diacritized", "ipa", _text_to_ipa, lossless=False))
