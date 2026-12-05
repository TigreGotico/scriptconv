from scriptconv.phonemizers._moved import deprecated_getattr
from scriptconv.phonemizers.base import BasePhonemizer, require_engine
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.openjtalk_engine import ENGINE_DISTRIBUTION, require_pyopenjtalk_plus


class OpenJTalkPhonemizer(BasePhonemizer):
    """Japanese readings from OpenJTalk, in Hepburn romaji or kana.

    The engine is pyopenjtalk-plus with onnxruntime. The backend refuses an
    install where another distribution owns the ``pyopenjtalk`` module, or
    where onnxruntime does not import, because those give other readings
    (:mod:`scriptconv.phonemizers.openjtalk_engine`).
    """
    engine_distribution = ENGINE_DISTRIBUTION

    SUPPORTED_LANGS = ["ja"]
    SUPPORTED_ALPHABETS = (Alphabet.HEPBURN, Alphabet.KANA)

    def __init__(self, alphabet=Alphabet.HEPBURN):
        super().__init__(alphabet)
        pyopenjtalk = require_pyopenjtalk_plus("The OpenJTalk phonemizer", "scriptconv[ja-phonemizers]")
        self.g2p = pyopenjtalk.g2p

    def phonemize_string(self, text: str, lang: str = "ja") -> str:
        self.get_lang(lang)
        return self.g2p(text, kana=self.alphabet == Alphabet.KANA)


class CutletPhonemizer(BasePhonemizer):
    engine_distribution = "cutlet"

    SUPPORTED_LANGS = ["ja"]
    SUPPORTED_ALPHABETS = (Alphabet.HEPBURN, Alphabet.KUNREI, Alphabet.NIHON)

    def __init__(self, alphabet=Alphabet.HEPBURN, use_foreign_spelling=False):
        # use_foreign_spelling writes the foreign spelling of a UniDic lemma
        # when it has one: "カツ" becomes "cutlet", not "katsu".
        super().__init__(alphabet)
        cutlet = require_engine("cutlet", "Cutlet", "ja-phonemizers")
        self.g2p = cutlet.Cutlet(alphabet)
        self.g2p.use_foreign_spelling = use_foreign_spelling

    def phonemize_string(self, text: str, lang: str = "ja") -> str:
        self.get_lang(lang)
        return self.g2p.romaji(text)


__getattr__ = deprecated_getattr(__name__)
