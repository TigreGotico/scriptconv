"""Tests for TugaphonePhonemizer sub-regional lect resolution.

A sub-regional lect tag such as ``pt-PT-x-lisbon`` or ``pt-PT-x-porto`` must
resolve to itself, and must phonemize distinctly from the generic country
lect and from every other sub-regional lect. A loose tag like ``pt`` must
still resolve to a default supported lect, and a non-Portuguese tag must be
rejected.
"""
import unittest
from unittest import mock

from scriptconv.frontend import FrontendConfig, TextFrontend
from scriptconv.phonemizers.pt import TugaphonePhonemizer


class TestTugaphoneSubregionalLects(unittest.TestCase):

    def setUp(self):
        self.pho = TugaphonePhonemizer()

    def test_subregional_lects_pass_through(self):
        self.assertEqual(TugaphonePhonemizer.get_lang("pt-PT-x-lisbon"), "pt-PT-x-lisbon")
        self.assertEqual(TugaphonePhonemizer.get_lang("pt-PT-x-porto"), "pt-PT-x-porto")

    def test_subregional_lects_produce_distinct_output(self):
        # Lisbon centralizes <ei> to [ɐj]; Porto merges /v/ into [b].
        self.assertIn("ˈpejʃ", self.pho.phonemize_string("O peixe", "pt-PT"))
        self.assertIn("ˈpɐjʃ", self.pho.phonemize_string("O peixe", "pt-PT-x-lisbon"))
        self.assertIn("ˈviɲu", self.pho.phonemize_string("O vinho", "pt-PT"))
        self.assertIn("ˈbiɲu", self.pho.phonemize_string("O vinho", "pt-PT-x-porto"))

    def test_loose_tag_still_resolves(self):
        # "pt" has no country/lect of its own; it must still resolve to a
        # default supported lect instead of raising.
        resolved = TugaphonePhonemizer.get_lang("pt")
        self.assertIn(resolved, ["pt-PT", "pt-BR", "pt-AO", "pt-MZ", "pt-TL"])

    def test_non_portuguese_still_rejected(self):
        with self.assertRaises(ValueError):
            TugaphonePhonemizer.get_lang("es")


class TestTugaphoneOwnsNormalize(unittest.TestCase):
    """The frontend leaves normalisation to tugaphone.

    tugaphone spells out numbers, dates and abbreviations itself, so the
    frontend must not run its ``normalizer`` hook before it, and the text must
    reach tugaphone as written, abbreviations and dates included.
    """

    TEXT = "O Dr. Silva chega a 25/12/2023."
    PUNCTUATED_TEXT = "Olá, Dr. Silva. Chega a 25/12/2023."

    @staticmethod
    def _frontend(normalizer, **config):
        return TextFrontend(FrontendConfig("pt-PT", normalizer=normalizer, **config),
                            TugaphonePhonemizer())

    @classmethod
    def _phonemes(cls, frontend):
        return [phoneme for sentence in frontend.phonemize_lazy(cls.TEXT)
                for phoneme in sentence]

    def test_normalizer_hook_is_not_called(self):
        calls = []
        frontend = self._frontend(lambda text, lang: calls.append((text, lang)) or text)
        self._phonemes(frontend)
        self.assertEqual(calls, [])

    def test_abbreviation_and_date_reach_tugaphone_as_written(self):
        inputs = []
        original = TugaphonePhonemizer.phonemize_string

        def recording(self, text, lang):
            inputs.append(text)
            return original(self, text, lang)

        frontend = self._frontend(lambda text, lang: text)
        with mock.patch.object(TugaphonePhonemizer, "phonemize_string", recording):
            self._phonemes(frontend)
        self.assertTrue(inputs, "tugaphone was never called")
        joined = " ".join(inputs)
        self.assertIn("Dr.", joined)
        self.assertIn("25/12/2023", joined)

    def test_keep_punctuation_keeps_the_marks_and_the_written_text(self):
        inputs = []
        original = TugaphonePhonemizer.phonemize_string

        def recording(self, text, lang):
            inputs.append(text)
            return original(self, text, lang)

        frontend = self._frontend(lambda text, lang: text, keep_punctuation=True)
        with mock.patch.object(TugaphonePhonemizer, "phonemize_string", recording):
            phonemes = [phoneme for sentence in frontend.phonemize_lazy(self.PUNCTUATED_TEXT)
                        for phoneme in sentence]
        joined = " ".join(inputs)
        self.assertTrue(inputs, "tugaphone was never called")
        self.assertIn("Dr.", joined)
        self.assertIn("25/12/2023", joined)
        self.assertIn(",", phonemes)
        self.assertIn(".", phonemes)

    def test_frontend_phonemes_equal_tugaphone_reading(self):
        from tugaphone import TugaPhonemizer
        frontend = self._frontend(lambda text, lang: text)
        frontend_phonemes = self._phonemes(frontend)
        direct = list(TugaPhonemizer().phonemize_sentence(self.TEXT, "pt-PT"))
        self.assertEqual(frontend_phonemes, direct)


if __name__ == "__main__":
    unittest.main()


class TestAbbreviationKeepsItsSentence(unittest.TestCase):
    """The sentence split does not cut after an abbreviation that tugaphone reads with the next word."""

    @classmethod
    def setUpClass(cls):
        cls.frontend = TextFrontend(FrontendConfig(lang="pt-BR", phonemizer="tugaphone"))
        cls.pho = cls.frontend.backend

    def flat(self, text):
        from scriptconv.frontend import Stages
        return "".join(self.frontend.phonemize_flat(text, Stages(lang="pt-BR")))

    def test_abbreviation_and_number_are_one_sentence(self):
        for text in ("Moro no apto. 31.",
                     "Ligue para o tel. 3333-4444 agora.",
                     "Veja a pág. 12 do manual.",
                     "O depto. de vendas fica no bl. B.",
                     "Fica no bl. 3, apto. 42."):
            self.assertEqual(self.pho.split_sentences(text, "pt-BR"), [text])

    def test_abbreviation_reads_as_the_full_word(self):
        pairs = {"Moro no apto. 31.": "Moro no apartamento 31.",
                 "Veja a pág. 12 do manual.": "Veja a página 12 do manual.",
                 "O depto. de vendas fica no bl. B.": "O departamento de vendas fica no bloco B.",
                 "Ligue para o tel. 3333-4444 agora.": "Ligue para o telefone 3333-4444 agora."}
        for text, spoken in pairs.items():
            self.assertEqual(self.flat(text), self.flat(spoken), text)

    def test_a_sentence_end_stays_a_cut(self):
        cuts = {"Chegou cedo. 31 pessoas vieram.": ["Chegou cedo.", "31 pessoas vieram."],
                "O Sr. Silva chegou. Ele mora na Av. Paulista, n.º 100.":
                    ["O Sr. Silva chegou.", "Ele mora na Av. Paulista, n.º 100."],
                "Custa R$ 1.299,90. Em 10x de R$ 129,99.": ["Custa R$ 1.299,90.", "Em 10x de R$ 129,99."],
                "Fica no bl. 3, apto. 42. Ligue antes.": ["Fica no bl. 3, apto. 42.", "Ligue antes."],
                "Que dia! 31 pessoas vieram.": ["Que dia!", "31 pessoas vieram."],
                # an abbreviation that tugaphone expands, at the end of its sentence
                "A empresa Ltda. Fechou ontem.": ["A empresa Ltda.", "Fechou ontem."],
                "Trabalho na Natura Ltda. Ela é boa.": ["Trabalho na Natura Ltda.", "Ela é boa."],
                "A firma é Ltda. 2020 foi um bom ano.": ["A firma é Ltda.", "2020 foi um bom ano."],
                # a lower-case word after a word that is no abbreviation
                "Vi um gato. iPhone novo saiu. Fim.": ["Vi um gato.", "iPhone novo saiu.", "Fim."],
                "O capítulo acaba aqui. e então começa outro.": ["O capítulo acaba aqui.", "e então começa outro."]}
        for text, sentences in cuts.items():
            self.assertEqual(self.pho.split_sentences(text, "pt-BR"), sentences)

    def test_sentence_end_after_an_abbreviation_keeps_its_stop(self):
        from scriptconv.frontend import Stages
        frontend = TextFrontend(FrontendConfig(lang="pt-BR", phonemizer="tugaphone"))
        frontend.backend.keep_punctuation = True
        for text in ("A empresa Ltda. Fechou ontem.", "Vi um gato. iPhone novo saiu."):
            phonemes = "".join(frontend.phonemize_flat(text, Stages(lang="pt-BR")))
            self.assertEqual(phonemes.count("."), 2, text)
        phonemes = "".join(frontend.phonemize_flat("Moro no apto. 31.", Stages(lang="pt-BR")))
        self.assertEqual(phonemes.count("."), 1)

    def test_joined_sentence_keeps_the_text_between(self):
        self.assertEqual(self.pho.split_sentences("Moro no apto.  31. Fim.", "pt-BR"), ["Moro no apto.  31.", "Fim."])

    def test_pt_pt_reads_the_same_cut(self):
        self.assertEqual(self.pho.split_sentences("Veja a pág. 12 do manual.", "pt-PT"), ["Veja a pág. 12 do manual."])


class TestOtherBackendsKeepTheSplit(unittest.TestCase):

    def test_default_split_is_quebra_frases(self):
        from quebra_frases import sentence_tokenize
        from scriptconv.phonemizers.base import BasePhonemizer
        text = "Moro no apto. 31. Chegou cedo. o resto vem depois."
        self.assertFalse(BasePhonemizer.continues_sentence(mock.Mock(), "Moro no apto.", "31.", "pt-BR"))
        self.assertEqual(BasePhonemizer.split_sentences(mock.Mock(continues_sentence=lambda *a: False), text, "pt"),
                         sentence_tokenize(text))
