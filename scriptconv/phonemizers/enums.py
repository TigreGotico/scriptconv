"""Enumerations shared across the phonemizer layer.

``Alphabet`` names the symbol set a phonemizer emits; ``Phonemizer`` names the
backend engine.  Both are ``str`` enums whose VALUES are wire format — voice
configuration files store them as plain strings — and must never change.
(Downstream TTS re-exports ``Phonemizer`` under its historical name
``PhonemeType``.)
"""
from enum import Enum

from scriptconv import _representation_ids as _ids


class Alphabet(str, Enum):
    UNICODE = "unicode"
    IPA = _ids.IPA
    ARPA = _ids.ARPA  # en
    SAMPA = "sampa"
    XSAMPA = _ids.XSAMPA
    RFE = _ids.RFE  # https://en.wikipedia.org/wiki/RFE_Phonetic_Alphabet
    HANGUL = _ids.HANGUL  # ko
    KANA = _ids.KANA  # ja
    HIRA = _ids.HIRA  # ja
    HEPBURN = "hepburn"  # ja romanization
    KUNREI = "kunrei"  # ja romanization
    NIHON = "nihon"  # ja romanization
    PINYIN = _ids.PINYIN  # zh
    BOPOMOFO = _ids.BOPOMOFO  # zh (zhuyin) — misaki v1.1 representation
    ERAAB = "eraab"  # fa
    COTOVIA = _ids.COTOVIA  # gl
    HANZI = _ids.HANZI  # zh
    BUCKWALTER = _ids.BUCKWALTER
    HALABI = _ids.HALABI  # ar — Halabi Arabic-Phonetiser phoneme notation
    CANGJIE = _ids.CANGJIE  # zh (Cangjie input method)
    VOSK = "vosk"  # ru — vosk-tts phoneme inventory (a0, bj, sch ...)
    MISAKI = _ids.MISAKI  # en — misaki and Kokoro codes: IPA with A I O Q W Y for diphthongs
    GRAPHEMES = "graphemes"  # plain text / grapheme input (user-side)
    AFRICA_G2P = "africa_g2p"  # africa-g2p native-orthography phoneme units (400+ African languages)


class Phonemizer(str, Enum):
    UNICODE = "unicode"  # unicode codepoints
    GRAPHEMES = "graphemes"  # text characters

    MISAKI = "misaki"  # back-compat dispatcher across misaki languages
    MISAKI_EN = "misaki_en"
    MISAKI_JA = "misaki_ja"
    MISAKI_ZH = "misaki_zh"  # representation follows alphabet: ipa (v1.0) | bopomofo (v1.1)
    MISAKI_KO = "misaki_ko"
    MISAKI_VI = "misaki_vi"
    ESPEAK = "espeak"
    ESPEAK_LT_ACCENT = "espeak_lt_accent"  # lithuanian espeak-ng IPA with the three pitch accents
    GRUUT = "gruut"
    GORUUT = "goruut"
    EPITRAN = "epitran"
    BYT5 = "byt5"
    CHARSIU = "charsiu"  # technically same as byt5, but needs special handling for whitespace
    TRANSPHONE = "transphone"
    PHONETISAURUS = "phonetisaurus"  # WFST g2p; language and symbols come from the model
    MIRANDESE = "mwl_phonemizer"  # mirandese (o2i specs); voice configs store this value

    DEEPPHONEMIZER = "deepphonemizer"  # en
    OPENPHONEMIZER = "openphonemizer"  # en
    G2PEN = "g2pen"  # en
    DIZIONE = "dizione"  # en-US (CMUdict lexicon, homograph rules, text rules)
    LEOKANI = "leokani"  # en-US (Kokoro/misaki codes; lexicon, ONNX letter-to-sound and context models)
    NEMO_IPA = "nemo_ipa"  # en-US (NVIDIA NeMo IpaG2p: ipa_cmudict-0.7b_nv23.01 plus heteronyms-052722)
    KOLOKWA = "kolokwa"  # lir, Liberian English (kolokwa-g2p model)

    TUGAPHONE = "tugaphone"  # pt
    G2PFA = "g2pfa"
    OPENJTALK = "openjtalk"  # ja
    OPENJTALK_PROSODY = "openjtalk_prosody"  # ja — OpenJTalk IPA with accent rise, fall and phrase marks
    CUTLET = "cutlet"  # ja
    PYKAKASI = "pykakasi"  # ja
    COTOVIA = "cotovia"  # galician; Cotovia phoneme notation, or IPA through pycotovia
    AHOTTS = "ahotts"  # basque
    PHONIKUD = "phonikud"  # hebrew
    HEBREW_IPA = "hebrew_ipa"  # hebrew — IPA with stress from text that carries niqqud
    TLTK = "tltk"  # thai — TLTK IPA with a tone digit per syllable
    PAWP = "pawp"  # nepali and english — the PAWP-TTS frontend, with a language per token
    TINY_VANYA = "tiny_vanya"  # russian and english — the Tiny Vanya frontend; eSpeak NG ru with corrected stress
    MANTOQ = "mantoq"  # arabic — the mantoq wrapper around Halabi's Arabic-Phonetiser
    HALABI = "halabi"  # arabic — raw Halabi Arabic-Phonetiser, no diacritizer (vowelized input only)
    IQRA = "iqra"  # arabic — Halabi phonetiser output post-processed to the IqraEval phoneme_ref convention
    VIPHONEME = "viphoneme"  # vietnamese
    G2PK = "g2pk"  # korean
    KOG2PK = "kog2p"  # korean
    G2PC = "g2pc"  # chinese
    G2PM = "g2pm"  # chinese
    G2PW = "g2pw"  # chinese (g2pW polyphone model; pinyin initials, finals and tones)
    PYPINYIN = "pypinyin"  # chinese
    XPINYIN = "xpinyin"  # chinese
    JIEBA = "jieba"  # chinese cut into words; no phonemes
    F5TTS_CHAR = "f5tts_char"  # the text as written, one token per character (Habibi-TTS, SILMA TTS)
    F5TTS_PINYIN = "f5tts_pinyin"  # F5-TTS convert_char_to_pinyin: hanzi as pinyin syllables, other characters as written
    VOSK = "vosk"  # russian; the Vosk phoneme inventory, not IPA
    TINYVOCA_RU = "tinyvoca_ru"  # russian; tiny-voca-ru IPA phones, stress from stressonnx ruaccent
    SHAMI = "shami"  # Levantine Arabic / English code-switching (ShamiVITS)
    ARBTOK = "arbtok"  # arabic (dialect-aware, undiacritized text; o2i lattice)
    EUSKAPHONE = "euskaphone"  # basque (dialect-aware; o2i lattice)
    BARRANQUENHO = "barranquenho"  # barranquenho (pt/es contact variety; o2i spec)
    ORTHOGRAPHY2IPA = "orthography2ipa"  # multilingual data-driven IPA (o2i lattice)
    AFRICA_G2P = "africa_g2p"  # rule-based G2P for 400+ African languages (native units or IPA)
    GHANA_G2P = "ghana_g2p"  # africa-g2p rules patched for 42 Ghanaian languages (native units or IPA)
    MATOUB_KAB = "matoub_kab"  # kabyle — the rule set agbalu/Matoub-82M was fitted on


# First release on PyPI that holds each member. The first 41 are the members of the first
# release that has the enum.
PHONEMIZER_SINCE: dict[Phonemizer, str] = {
    Phonemizer.UNICODE: "0.0.3a12",
    Phonemizer.GRAPHEMES: "0.0.3a12",
    Phonemizer.MISAKI: "0.0.3a12",
    Phonemizer.MISAKI_EN: "0.0.3a12",
    Phonemizer.MISAKI_JA: "0.0.3a12",
    Phonemizer.MISAKI_ZH: "0.0.3a12",
    Phonemizer.MISAKI_KO: "0.0.3a12",
    Phonemizer.MISAKI_VI: "0.0.3a12",
    Phonemizer.ESPEAK: "0.0.3a12",
    Phonemizer.GRUUT: "0.0.3a12",
    Phonemizer.GORUUT: "0.0.3a12",
    Phonemizer.EPITRAN: "0.0.3a12",
    Phonemizer.BYT5: "0.0.3a12",
    Phonemizer.CHARSIU: "0.0.3a12",
    Phonemizer.TRANSPHONE: "0.0.3a12",
    Phonemizer.MIRANDESE: "0.0.3a12",
    Phonemizer.DEEPPHONEMIZER: "0.0.3a12",
    Phonemizer.OPENPHONEMIZER: "0.0.3a12",
    Phonemizer.G2PEN: "0.0.3a12",
    Phonemizer.TUGAPHONE: "0.0.3a12",
    Phonemizer.G2PFA: "0.0.3a12",
    Phonemizer.OPENJTALK: "0.0.3a12",
    Phonemizer.CUTLET: "0.0.3a12",
    Phonemizer.PYKAKASI: "0.0.3a12",
    Phonemizer.COTOVIA: "0.0.3a12",
    Phonemizer.AHOTTS: "0.0.3a12",
    Phonemizer.PHONIKUD: "0.0.3a12",
    Phonemizer.MANTOQ: "0.0.3a12",
    Phonemizer.VIPHONEME: "0.0.3a12",
    Phonemizer.G2PK: "0.0.3a12",
    Phonemizer.KOG2PK: "0.0.3a12",
    Phonemizer.G2PC: "0.0.3a12",
    Phonemizer.G2PM: "0.0.3a12",
    Phonemizer.PYPINYIN: "0.0.3a12",
    Phonemizer.XPINYIN: "0.0.3a12",
    Phonemizer.JIEBA: "0.0.3a12",
    Phonemizer.SHAMI: "0.0.3a12",
    Phonemizer.ARBTOK: "0.0.3a12",
    Phonemizer.EUSKAPHONE: "0.0.3a12",
    Phonemizer.BARRANQUENHO: "0.0.3a12",
    Phonemizer.ORTHOGRAPHY2IPA: "0.0.3a12",
    Phonemizer.VOSK: "0.0.4a10",
    Phonemizer.AFRICA_G2P: "0.0.4a14",
    Phonemizer.HALABI: "0.0.4a19",
    Phonemizer.IQRA: "0.0.4a19",
    Phonemizer.GHANA_G2P: "0.0.4a30",
    Phonemizer.PHONETISAURUS: "0.0.4a31",
    Phonemizer.MATOUB_KAB: "0.0.4a32",
    Phonemizer.DIZIONE: "0.0.4a99",
    Phonemizer.G2PW: "0.0.4a103",
    Phonemizer.F5TTS_CHAR: "0.0.4a110",
    Phonemizer.F5TTS_PINYIN: "0.0.4a110",
    Phonemizer.LEOKANI: "0.0.4a136",
    Phonemizer.KOLOKWA: "0.0.4a137",
    Phonemizer.ESPEAK_LT_ACCENT: "0.0.4a140",
    Phonemizer.OPENJTALK_PROSODY: "0.0.4a142",
    Phonemizer.HEBREW_IPA: "0.0.4a142",
    Phonemizer.TLTK: "0.0.4a142",
    Phonemizer.NEMO_IPA: "0.0.4a151",
    Phonemizer.PAWP: "0.0.4a193",
    Phonemizer.TINYVOCA_RU: "0.0.4a197",
    Phonemizer.TINY_VANYA: "0.0.4a198",
}
