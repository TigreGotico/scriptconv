from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.base import BasePhonemizer, require_engine


class PhonikudPhonemizer(BasePhonemizer):
    engine_distribution = "phonikud"

    SUPPORTED_LANGS = ["he"]

    def __init__(self):
        self.g2p = require_engine("phonikud", "Hebrew", "he").phonemize
        super().__init__(Alphabet.IPA)

    def phonemize_string(self, text: str, lang: str = "he") -> str:
        self.get_lang(lang)
        return self.g2p(text)
