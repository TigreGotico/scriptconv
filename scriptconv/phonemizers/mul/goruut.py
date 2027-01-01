"""Text to IPA with goruut."""

import subprocess
import weakref

from linguatag import standardize_lang

from scriptconv.diacritics import _diacritizer_family, strip_diacritics
from scriptconv.phonemizers.base import BasePhonemizer, require_engine
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.mul.cantonese import _is_hk_cantonese


def _stop_goruut_server(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


class GoruutPhonemizer(BasePhonemizer):
    """Text to IPA with pygoruut (https://github.com/neurlang/pygoruut/).

    With *remote_url*, such as ``"https://hashtron.cloud"``, a remote server
    reads the text; without it, a local goruut server starts.
    """

    engine_distribution = "pygoruut"
    GORUUT_LANGS_NON_STD = [
        'BengaliDhaka', 'BengaliRahr', 'MalayArab', 'VietnameseCentral', 'VietnameseSouthern',
        'EnglishAmerican', 'EnglishBritish', 'NahuatlClassical', 'Hebrew2', 'Hebrew3',
        'MinnanTawianese', 'MinnanHokkien', 'MinnanTawianese2', 'MinnanHokkien2']
    ISO639 = {
        "af": "Afrikaans",
        "am": "Amharic",
        "ar": "Arabic",
        "az": "Azerbaijani",
        "be": "Belarusian",
        "bn": "Bengali",
        "my": "Burmese",
        "ceb": "Cebuano",
        "ce": "Chechen",
        "zh": "ChineseMandarin",
        "cs": "Czech",
        "da": "Danish",
        "nl": "Dutch",
        "dz": "Dzongkha",
        "en": "English",
        "eo": "Esperanto",
        "fa": "Farsi",
        "fi": "Finnish",
        "fr": "French",
        "de": "German",
        "el": "Greek",
        "gu": "Gujarati",
        "ha": "Hausa",
        "he": "Hebrew",
        "hi": "Hindi",
        "hu": "Hungarian",
        "is": "Icelandic",
        "id": "Indonesian",
        "tts": "Isan",
        "it": "Italian",
        "jam": "Jamaican",
        "ja": "Japanese",
        "jv": "Javanese",
        "kk": "Kazakh",
        "ko": "Korean",
        "lb": "Luxembourgish",
        "mk": "Macedonian",
        "ml": "Malayalam",
        "ms": "MalayLatin",
        "mt": "Maltese",
        "mr": "Marathi",
        "mn": "Mongolian",
        "ne": "Nepali",
        "no": "Norwegian",
        "ps": "Pashto",
        "pl": "Polish",
        "pt": "Portuguese",
        "pa": "Punjabi",
        "ro": "Romanian",
        "ru": "Russian",
        "sk": "Slovak",
        "es": "Spanish",
        "sw": "Swahili",
        "sv": "Swedish",
        "ta": "Tamil",
        "te": "Telugu",
        "th": "Thai",
        "bo": "Tibetan",
        "tr": "Turkish",
        "uk": "Ukrainian",
        "ur": "Urdu",
        "ug": "Uyghur",
        "vi": "VietnameseNorthern",
        "zu": "Zulu",
        "hy": "Armenian",
        "eu": "Basque",
        "bg": "Bulgarian",
        "ca": "Catalan",
        "ny": "Chichewa",
        "hr": "Croatian",
        "et": "Estonian",
        "gl": "Galician",
        "ka": "Georgian",
        "km": "KhmerCentral",
        "lo": "Lao",
        "lv": "Latvian",
        "lt": "Lithuanian",
        "sr": "Serbian",
        "tl": "Tagalog",
        "yo": "Yoruba",
        "sq": "Albanian",
        "an": "Aragonese",
        "as": "Assamese",
        "ba": "Bashkir",
        "bpy": "BishnupriyaManipuri",
        "bs": "Bosnian",
        "chr": "Cherokee",
        "cu": "Chuvash",
        "gla": "GaelicScottish",
        "gle": "GaelicIrish",
        "kl": "Greenlandic",
        "gn": "Guarani",
        "ht": "HaitianCreole",
        "haw": "Hawaiian",
        "io": "Ido",
        "ia": "Interlingua",
        "kn": "Kannada",
        "quc": "Kiche",
        "kok": "Konkani",
        "ku": "Kurdish",
        "ky": "Kyrgyz",
        "qdb": "LangBelta",
        "ltg": "Latgalian",
        "la": "LatinClassical",
        "lat": "LatinEcclesiastical",
        "lfn": "LinguaFrancaNova",
        "jbo": "Lojban",
        "smj": "LuleSaami",
        "mi": "Maori",
        "nah": "NahuatlCentral",
        "nci": "NahuatlMecayapan",
        "ncz": "NahuatlTetelcingo",
        "nog": "Nogai",
        "om": "Oromo",
        "pap": "Papiamento",
        "qu": "Quechua",
        "qya": "Quenya",
        "tn": "Setswana",
        "shn": "ShanTaiYai",
        "sjn": "Sindarin",
        "sd": "Sindhi",
        "si": "Sinhala",
        "sl": "Slovenian",
        "tt": "Tatar",
        "tk": "Turkmen",
        "uz": "Uzbek",
        "cyw": "WelshNorth",
        "cys": "WelshSouth",
        "yue": "Cantonese"
    }

    def __init__(self, remote_url=None):
        super().__init__(Alphabet.IPA)
        Pygoruut = require_engine("pygoruut.pygoruut", "Goruut", "goruut").Pygoruut
        PygoruutLanguages = require_engine("pygoruut.pygoruut_languages", "Goruut", "goruut").PygoruutLanguages

        self.pygoruut_langs = PygoruutLanguages()
        self._server_finalizer = None
        if remote_url is not None:
            self.pygoruut = Pygoruut(api=remote_url)
        else:
            self.pygoruut = Pygoruut()
            # Pygoruut.__del__ never runs: its stderr drainer thread holds the
            # instance, so the server outlives the process unless stopped here.
            self._server_finalizer = weakref.finalize(
                self, _stop_goruut_server, self.pygoruut.process)

    def close(self) -> None:
        """Stop the local goruut server that this phonemizer started.

        The server also stops when the phonemizer is garbage-collected and at
        interpreter exit. A remote server is never stopped.
        """
        if self._server_finalizer is not None:
            self._server_finalizer()

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        """The goruut language name closest to *target_lang*; raises ValueError when none is close."""
        if target_lang in cls.GORUUT_LANGS_NON_STD:
            return target_lang
        english = standardize_lang(target_lang)
        if english == "en-US":
            return 'EnglishAmerican'
        if english == "en-GB":
            return 'EnglishBritish'
        if _is_hk_cantonese(target_lang):
            return cls.ISO639["yue"]
        lang = cls.match_lang(target_lang, list(cls.ISO639))
        return cls.ISO639[lang]

    def phonemize_string(self, text: str, lang: str) -> str:
        # goruut's dicts/<lang>/language.json maps give no stress symbol for a
        # combining acute or grave, so a stress mark only leaves a source-script
        # letter in the IPA or moves the vowel. dicts/arabic and dicts/hebrew3
        # map tashkeel and niqqud, so those marks reach goruut unchanged.
        if _diacritizer_family(lang) == "stress":
            text = strip_diacritics(text, lang)
        lang = self.get_lang(lang)
        return str(self.pygoruut.phonemize(language=lang, sentence=text))
