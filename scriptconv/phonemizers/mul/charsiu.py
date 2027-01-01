"""Text to IPA with a Charsiu ByT5 ONNX model."""

from typing import Optional, Sequence

from scriptconv.phonemizers.mul.byt5 import ByT5Phonemizer
from scriptconv.phonemizers.mul.cantonese import _is_hk_cantonese
from scriptconv.phonemizers.mul.session import ProviderSpec


class CharsiuPhonemizer(ByT5Phonemizer):
    """Text to IPA with a Charsiu ByT5 ONNX model, one word at a time."""
    MODEL2URL = {
        "Jarbas/charsiu_g2p_multilingual_byT5_tiny_16_layers_100_onnx": "https://huggingface.co/Jarbas/charsiu_g2p_multilingual_byT5_tiny_16_layers_100_onnx/resolve/main/charsiu_g2p_multilingual_byT5_tiny_16_layers_100.onnx"
    }
    BYT5_LANGS = ['ady', 'afr', 'sqi', 'amh', 'ara', 'arg', 'arm-e', 'arm-w', 'aze', 'bak', 'eus', 'bel', 'ben', 'bos',
                  'bul', 'bur', 'cat', 'yue', 'zho-t', 'zho-s', 'min', 'cze', 'dan', 'dut', 'eng-uk', 'eng-us', 'epo',
                  'est', 'fin', 'fra', 'fra-qu', 'gla', 'geo', 'ger', 'gre', 'grc', 'grn', 'guj', 'hin', 'hun', 'ido',
                  'ind', 'ina', 'ita', 'jam', 'jpn', 'kaz', 'khm', 'kor', 'kur', 'lat-clas', 'lat-eccl', 'lit', 'ltz',
                  'mac', 'mlt', 'tts', 'nob', 'ori', 'pap', 'fas', 'pol', 'por-po', 'por-bz', 'ron', 'rus', 'san',
                  'srp', 'hbs-latn', 'hbs-cyrl', 'snd', 'slo', 'slv', 'spa', 'spa-latin', 'spa-me', 'swa', 'swe', 'tgl',
                  'tam', 'tat', 'tha', 'tur', 'tuk', 'ukr', 'vie-n', 'vie-c', 'vie-s', 'wel-nw', 'wel-sw', 'ice', 'ang',
                  'gle', 'enm', 'syc', 'glg', 'sme', 'egy']
    SUPPORTED_LANGS = BYT5_LANGS
    # BCP-47 tags for the labels whose code does not name the script of their
    # CharsiuG2P data:
    # - srp (dicts/srp.tsv) is Serbian in Cyrillic. It ties with hbs-cyrl, so a
    #   Serbian request in Cyrillic picks srp only because srp comes first in
    #   BYT5_LANGS.
    # - zho-s and zho-t are Mandarin in Simplified and Traditional script. The
    #   cmn tags keep Cantonese, Hokkien and the other Chinese languages away.
    # - kur is Central Kurdish in Arabic script. A Kurmanji request in Latin
    #   script must not reach it.
    # - fra-qu is Quebec French (tu t͡sy). Read as a code, its suffix names Europe.
    # - arm-w is Western Armenian (պապ bɑb), which has its own code.
    # spa-me has no tag: it holds the same readings as spa, and the model scores
    # lower with its prompt, so Spanish requests keep spa.
    MATCH_TAGS = {"srp": "sr-Cyrl", "zho-s": "cmn-Hans", "zho-t": "cmn-Hant", "kur": "ckb",
                  "fra-qu": "fr-CA", "arm-w": "hyw"}

    def __init__(self, model: Optional[str] = None, tokenizer_config: Optional[str] = None,
                 providers: Optional[Sequence[ProviderSpec]] = None):
        model = model or "Jarbas/charsiu_g2p_multilingual_byT5_tiny_16_layers_100_onnx"
        super().__init__(model, tokenizer_config, providers)

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        """The closest label of BYT5_LANGS, matched through MATCH_TAGS; raises ValueError when none is close."""
        if _is_hk_cantonese(target_lang):
            return "yue"
        if target_lang.lower() in cls.BYT5_LANGS:
            return target_lang.lower()
        tags = {cls.MATCH_TAGS.get(label, label): label for label in cls.BYT5_LANGS}
        return tags[cls.match_lang(target_lang, list(tags))]

    def phonemize_string(self, text: str, lang: str) -> str:
        # The Charsiu models read one word: whitespace breaks them.
        return " ".join([self._infer_onnx(w, lang) for w in text.split()])
