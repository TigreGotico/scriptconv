"""A backend reads the clause mark only in the languages it declares.

A backend that declares a language in ``clause_mark_langs`` gets each chunk
without punctuation, then the mark that ends the clause, so a rule that reads
the mark (a question in Mirandese) can fire. Any other backend gets the chunk
without punctuation, as before.
"""
import unittest
from unittest.mock import patch

from scriptconv.phonemizers.base import BasePhonemizer


class Recorder(BasePhonemizer):
    """A backend that returns the text it receives and records each call."""

    def __init__(self):
        super().__init__()
        self.seen = []

    def phonemize_string(self, text: str, lang: str) -> str:
        self.seen.append(text)
        return text


class ReadsMirandeseMark(Recorder):
    clause_mark_langs = frozenset({"mwl"})


def _seen(backend, text, lang="mwl", keep_punctuation=False):
    backend.keep_punctuation = keep_punctuation
    backend.phonemize_to_list(text, lang)
    return backend.seen


class TestDeclaredBackend(unittest.TestCase):
    def test_question_keeps_its_mark(self):
        for keep in (False, True):
            with self.subTest(keep_punctuation=keep):
                self.assertEqual(_seen(ReadsMirandeseMark(), "Cumo te chamas?", keep_punctuation=keep),
                                 ["Cumo te chamas?"])

    def test_each_sentence_keeps_its_own_mark(self):
        self.assertEqual(_seen(ReadsMirandeseMark(), "Cumo te chamas? Bien, oubrigado!"),
                         ["Cumo te chamas?", "Bien oubrigado!"])

    def test_clauses_keep_their_marks_with_keep_punctuation(self):
        self.assertEqual(_seen(ReadsMirandeseMark(), "Bien, oubrigado.", keep_punctuation=True),
                         ["Bien,", "oubrigado."])

    def test_text_with_no_mark_gets_none(self):
        self.assertEqual(_seen(ReadsMirandeseMark(), "Cumo te chamas"), ["Cumo te chamas"])

    def test_a_mark_inside_quotes_is_read_as_the_mark(self):
        self.assertEqual(_seen(ReadsMirandeseMark(), "Cumo te chamas?»"), ["Cumo te chamas?"])

    def test_a_chunk_cut_at_a_semicolon_keeps_it(self):
        self.assertEqual(_seen(ReadsMirandeseMark(), "Bien; i tu?"), ["Bien;", "i tu?"])

    def test_an_ellipsis_is_no_clause_mark(self):
        # chunk_text cuts at the ellipsis, so an empty chunk follows it
        self.assertEqual(_seen(ReadsMirandeseMark(), "Bien..."), ["Bien", ""])

    def test_variety_tags_match_the_declaration(self):
        for lang in ("mwl-PT", "mwl-x-sendim"):
            with self.subTest(lang=lang):
                self.assertEqual(ReadsMirandeseMark().reads_clause_mark(lang), True)

    def test_another_language_gets_no_mark(self):
        self.assertEqual(_seen(ReadsMirandeseMark(), "Como te chamas?", lang="pt"), ["Como te chamas"])


class TestUndeclaredBackend(unittest.TestCase):
    def test_question_loses_its_mark(self):
        for keep in (False, True):
            with self.subTest(keep_punctuation=keep):
                self.assertEqual(_seen(Recorder(), "Cumo te chamas?", keep_punctuation=keep),
                                 ["Cumo te chamas"])


class TestMirandese(unittest.TestCase):
    def setUp(self):
        try:
            import orthography2ipa  # noqa: F401
        except ImportError:
            self.skipTest("needs the o2i extra")

    def test_frontend_hands_the_question_mark_to_the_backend(self):
        from scriptconv.frontend import FrontendConfig, Stages, TextFrontend
        from scriptconv.phonemizers.mwl import MirandesePhonemizer
        for keep in (False, True):
            for normalize in (False, True):
                with self.subTest(keep_punctuation=keep, normalize=normalize):
                    frontend = TextFrontend(FrontendConfig(
                        lang="mwl", keep_punctuation=keep, stages=Stages(normalize=normalize)))
                    seen = []
                    read = MirandesePhonemizer.phonemize_string

                    def spy(backend, text, lang="mwl"):
                        seen.append(text)
                        return read(backend, text, lang)

                    with patch.object(MirandesePhonemizer, "phonemize_string", spy):
                        frontend.phonemize("Cumo te chamas?")
                    self.assertEqual(seen, ["Cumo te chamas?"])

    def test_phonemes_do_not_change_while_the_spec_ignores_the_mark(self):
        # the mwl spec of orthography2ipa reads no clause mark yet, so the
        # declared backend gives the phonemes of the undeclared one
        from scriptconv.phonemizers.mwl import MirandesePhonemizer
        text = "Cumo te chamas? Bien, oubrigado! I tu; stás bien."
        for keep in (False, True):
            with self.subTest(keep_punctuation=keep):
                declared = MirandesePhonemizer()
                declared.keep_punctuation = keep
                undeclared = MirandesePhonemizer()
                undeclared.keep_punctuation = keep
                undeclared.clause_mark_langs = frozenset()
                self.assertEqual(declared.phonemize(text, "mwl"), undeclared.phonemize(text, "mwl"))

    def test_revision_names_the_clause_mark(self):
        from scriptconv.phonemizers.mwl import MirandesePhonemizer
        from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer
        self.assertIn(";clause_mark", MirandesePhonemizer().identity("mwl").revision)
        self.assertIn(";clause_mark", Orthography2IPAPhonemizer().identity("mwl").revision)
        self.assertNotIn("clause_mark", Orthography2IPAPhonemizer().identity("pt").revision)


if __name__ == "__main__":
    unittest.main()
