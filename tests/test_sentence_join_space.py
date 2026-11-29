"""A sentence that ends in a clause symbol keeps one space before the next sentence.

espeak-ng writes ``ɔlˈa! ʒˈa.`` for ``Olá! Já.`` in one call, so the word
break between the two sentences stays in the flat stream
(TigreGotico/scriptconv-copyleft#13, #25).
"""
import unittest

from scriptconv.frontend import FrontendConfig, TextFrontend
from scriptconv.phonemizers import BasePhonemizer
from scriptconv.phonemizers.base import join_sentences

READINGS = {"Olá": "ɔlˈa", "Já": "ʒˈa", "Às 16:30": "ˈaʃ dʒzˈɐjʃ i tɾˈitɐ"}


class StubPhonemizer(BasePhonemizer):
    """Reads each clause from a fixed table, as espeak-ng reads these clauses."""

    def phonemize_string(self, text: str, lang: str) -> str:
        return READINGS[text]


class TestSentenceJoinSpace(unittest.TestCase):

    def flat(self, text):
        backend = StubPhonemizer()
        backend.keep_punctuation = True
        return "".join(backend.phonemize_to_list(text, "pt"))

    def test_two_sentences_keep_one_space(self):
        self.assertEqual(self.flat("Olá! Já."), "ɔlˈa! ʒˈa.")

    def test_a_time_before_a_mark_keeps_one_space(self):
        self.assertEqual(self.flat("Às 16:30! Já."), "ˈaʃ dʒzˈɐjʃ i tɾˈitɐ! ʒˈa.")

    def test_the_frontend_stream_keeps_one_space(self):
        frontend = TextFrontend(FrontendConfig("pt", keep_punctuation=True), StubPhonemizer())
        self.assertEqual("".join(frontend.phonemize_flat("Olá! Já.")), "ɔlˈa! ʒˈa.")

    def test_join_sentences_keeps_one_space(self):
        self.assertEqual("".join(join_sentences([list("ɔlˈa!"), list("ʒˈa.")])), "ɔlˈa! ʒˈa.")

    def test_a_sentence_that_ends_in_a_space_gets_no_second_space(self):
        self.assertEqual("".join(join_sentences([list("ɔlˈa; "), list("ʒˈa.")])), "ɔlˈa; ʒˈa.")
