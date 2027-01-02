"""Text to IPA with epitran."""

import shutil
from typing import Dict

from linguatag import LanguageTag, LanguageTagError, parse_tag, standardize_lang

from scriptconv.phonemizers.base import (
    BasePhonemizer,
    UnsupportedLanguageError,
    require_engine,
)
from scriptconv.phonemizers.enums import Alphabet


class EpitranPhonemizer(BasePhonemizer):
    """Text to IPA with epitran, one rule map per language and script."""

    engine_distribution = "epitran"
    EPITRAN_LANGS = ['hsn-Latn', 'ful-Latn', 'jpn-Kana', 'tel-Telu', 'nld-Latn', 'aze-Latn', 'amh-Ethi-pp',
                     'msa-Latn', 'spa-Latn-eu', 'ori-Orya', 'bxk-Latn', 'spa-Latn', 'kir-Cyrl', 'lij-Latn', 'kin-Latn',
                     'ces-Latn', 'sin-Sinh', 'urd-Arab', 'vie-Latn', 'gan-Latn', 'fra-Latn', 'nan-Latn', 'kaz-Latn',
                     'swe-Latn', 'jpn-Kana-red', 'tam-Taml', 'sag-Latn', 'csb-Latn', 'pii-latn_Holopainen2019', 'yue-Latn',
                     'got-Latn', 'tur-Latn', 'aar-Latn', 'jav-Latn', 'ita-Latn', 'sna-Latn', 'ilo-Latn', 'tam-Taml-red',
                     'kmr-Latn', 'uzb-Cyrl', 'amh-Ethi', 'mya-Mymr', 'aii-Syrc', 'lit-Latn', 'kmr-Latn-red',
                     'hat-Latn-bab', 'ltc-Latn-bax', 'quy-Latn', 'hau-Latn', 'ood-Latn-alv',
                     'run-Latn', 'orm-Latn', 'ind-Latn', 'kir-Latn', 'mal-Mlym', 'ben-Beng', 'hun-Latn', 'uew',
                     'sqi-Latn', 'jpn-Hira', 'deu-Latn-np', 'xho-Latn', 'fra-Latn-rev', 'fra-Latn-np', 'kaz-Cyrl-bab',
                     'jpn-Hira-red', 'glg-Latn', 'uig-Arab', 'amh-Ethi-red', 'zul-Latn', 'hin-Deva',
                     'uzb-Latn', 'tir-Ethi', 'kaz-Cyrl', 'mlt-Latn', 'deu-Latn-nar', 'est-Latn', 'eng-Latn',
                     'pii-latn_Wiktionary', 'ckb-Arab', 'nya-Latn', 'mon-Cyrl-bab', 'fra-Latn-p', 'ood-Latn-sax',
                     'ukr-Cyrl', 'tgl-Latn', 'lsm-Latn', 'kor-Hang', 'lav-Latn', 'generic-Latn', 'tur-Latn-red',
                     'srp-Latn', 'tir-Ethi-red', 'kbd-Cyrl', 'hrv-Latn', 'srp-Cyrl', 'tpi-Latn', 'khm-Khmr', 'jam-Latn',
                     'ben-Beng-east', 'por-Latn', 'cmn-Latn', 'cat-Latn', 'tha-Thai', 'ara-Arab', 'ben-Beng-red',
                     'fin-Latn', 'hmn-Latn', 'lez-Cyrl', 'fas-Arab', 'lao-Laoo-prereform', 'mar-Deva', 'yor-Latn',
                     'ron-Latn', 'tgl-Latn-red', 'lao-Laoo', 'deu-Latn', 'pan-Guru', 'tuk-Latn', 'tir-Ethi-pp', 'rus-Cyrl',
                     'swa-Latn', 'ceb-Latn', 'wuu-Latn', 'hak-Latn', 'mri-Latn', 'epo-Latn', 'pol-Latn',
                     'tur-Latn-bab', 'kat-Geor', 'tgk-Cyrl', 'aze-Cyrl', 'swa-Latn-red', 'tuk-Cyrl',
                     'nan-Latn-tl', 'zha-Latn', 'cjy-Latn', 'ava-Cyrl', 'som-Latn', 'kir-Arab']

    def __init__(self):
        super().__init__(Alphabet.IPA)
        epitran = require_engine("epitran", "Epitran", "epitran")
        self.epitran = epitran
        self._epis: Dict[str, epitran.Epitran] = {}

    @classmethod
    def get_lang(cls, target_lang: str) -> str:
        """The closest code of EPITRAN_LANGS.

        Raises:
            ValueError: If no code is close, or if the tag is Japanese without
                a Kana or Hira script subtag. A refused Korean tag gets a hint
                to use ko-Hang or kor-Hang.
        """
        # Each epitran Japanese map converts one kana script. Kanji and the
        # other kana script pass through unchanged, so a request for Jpan or
        # Hrkt text would come back half converted.
        try:
            tag = parse_tag(standardize_lang(target_lang or ""))
        except LanguageTagError:
            tag = LanguageTag()
        language = tag.language
        if language == "ja" and tag.script not in ("Kana", "Hira"):
            raise UnsupportedLanguageError(f"unsupported language code: {target_lang} "
                             "(epitran reads Japanese kana only; use ja-Kana or ja-Hira)")
        try:
            return cls.match_lang(target_lang, cls.EPITRAN_LANGS)
        except ValueError as err:
            # The epitran Korean map converts Hangul only. A bare Korean tag
            # means the Kore script, Hangul plus Hanja, and Hanja passes
            # through unchanged, so the match refuses it.
            if language == "ko":
                raise ValueError(f"{err} (epitran reads Korean in Hangul; "
                                 "use ko-Hang or kor-Hang)") from err
            raise

    def phonemize_string(self, text: str, lang: str) -> str:
        lang = self.get_lang(lang)
        # epitran reads English through Flite's lex_lookup; without it, epitran
        # logs a warning and fails with KeyError('') on an empty ARPAbet string
        if lang == "eng-Latn" and shutil.which("lex_lookup") is None:
            raise RuntimeError("epitran English (eng-Latn) needs lex_lookup "
                               "from Flite, and lex_lookup is not on PATH")
        epi = self._epis.get(lang)
        if epi is None:
            epi = self.epitran.Epitran(lang)
            self._epis[lang] = epi
        return epi.transliterate(text)
