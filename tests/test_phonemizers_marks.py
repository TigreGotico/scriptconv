"""Clause marks next to a digit, and a colon inside a word, in ``remove_punctuation`` and ``chunk_text``."""
import unittest

import pytest

from scriptconv.frontend import FrontendConfig, TextFrontend
from scriptconv.phonemizers import BasePhonemizer, GraphemePhonemizer


class TestMarksAfterADigitAndInAWord(unittest.TestCase):
    """tts-punctuation: a "!" or "?" with no space after it "is no clause
    break and gives no token, but it still separates two words, so it becomes
    a space"; a number is a word. "The rule that a mark must be followed by a
    space stays for the other marks, so `10,4` and `16:30` never split."""

    def test_a_mark_after_a_digit_separates_two_words(self):
        self.assertEqual(BasePhonemizer.remove_punctuation("Pay 4.50!They go."), "Pay 4.50 They go")
        self.assertEqual(BasePhonemizer.remove_punctuation("Pay 4.50?!They go."), "Pay 4.50 They go")

    def test_a_mark_between_two_digits_stays(self):
        self.assertEqual(BasePhonemizer.remove_punctuation("16!30"), "16!30")

    def test_the_grapheme_backend_reads_a_mark_after_a_digit_as_a_space(self):
        for keep, end in ((False, ""), (True, ".")):
            with self.subTest(keep_punctuation=keep):
                frontend = TextFrontend(FrontendConfig("en", keep_punctuation=keep), GraphemePhonemizer())
                self.assertEqual(frontend.phonemize_flat("Pay 4.50!They go."), list("pay 4.50 they go" + end))

    def test_a_colon_at_the_end_of_the_text_cuts_it(self):
        self.assertEqual(BasePhonemizer.chunk_text("Disse isto:")[0], ("Disse isto", ":", False))

    def test_a_colon_inside_a_word_does_not_cut_it(self):
        # FLORES-200 ben_Beng devtest writes "নি:সন্দেহে" ("without doubt") with an ASCII colon
        self.assertEqual(BasePhonemizer.chunk_text("নি:সন্দেহে ভালো।"), [("নি:সন্দেহে ভালো।", ".", True)])
        self.assertEqual(["".join(chunk) for chunk in GraphemePhonemizer().phonemize("নি:সন্দেহে ভালো।", "bn")],
                         ["নিসন্দেহে ভালো"])

    def test_the_word_reads_the_same_with_punctuation_on_and_off(self):
        on = GraphemePhonemizer()
        on.keep_punctuation = True
        self.assertEqual(on.phonemize_to_list("নি:সন্দেহে ভালো।", "bn"),
                         GraphemePhonemizer().phonemize_to_list("নি:সন্দেহে ভালো।", "bn"))

    def test_a_colon_or_semicolon_before_whitespace_still_cuts(self):
        self.assertEqual(BasePhonemizer.chunk_text("Nota: fim; sim."),
                         [("Nota", ":", False), ("fim", ";", False), ("sim.", ".", True)])


@pytest.mark.parametrize("mark", ["/", "(", ")", "[", "]", "\u2026", "...", "....",
                                  '"', "\u201c", "\u201d", "\u201e", "\u00ab", "\u00bb"])
def test_a_mark_glued_between_two_letters_is_one_space(mark):
    assert BasePhonemizer.remove_punctuation(f"yes{mark}no") == "yes no"
    assert BasePhonemizer.remove_punctuation(f"d\u00e9j\u00e0{mark}\u043c\u0438\u0440") == "d\u00e9j\u00e0 \u043c\u0438\u0440"


@pytest.mark.parametrize("text, expected", [
    ("word(note)", "word note"),
    ("either/or", "either or"),
    ("he said\u201cyes\u201dand", "he said yes and"),
    ("wait\u2026what", "wait what"),
    ("wait...what", "wait what"),
    ("na\u0301/no", "na\u0301 no"),
    ('said("yes")and', "said yes and"),
    ("a)/b", "a b"),
    ("a\u2026(b", "a b"),
    ("a([b])c", "a b c"),
    ("(a)(b)", "a b"),
    ("a\u00ab\u00bbb", "a b"),
    ('end."Start', "end Start"),
    ("a./b", "a b"),
])
def test_glued_marks_in_words(text, expected):
    assert BasePhonemizer.remove_punctuation(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("end.Start", "end Start"),
    ("\u00e9l.\u00d1u", "\u00e9l \u00d1u"),
    ("\u0434\u043e\u043c.\u041c\u0438\u0440", "\u0434\u043e\u043c \u041c\u0438\u0440"),
    ("End.start", "Endstart"),
    ("END.START", "ENDSTART"),
    ("e.g", "eg"),
    ("U.S.A", "USA"),
    ("a.m", "am"),
    ("www.example.com", "wwwexamplecom"),
    ("i.e", "ie"),
    ("\u0645\u0631\u062d\u0628\u0627.\u0643\u062a\u0627\u0628", "\u0645\u0631\u062d\u0628\u0627\u0643\u062a\u0627\u0628"),
    ("\u4e16\u754c.\u4f60\u597d", "\u4e16\u754c\u4f60\u597d"),
])
def test_a_full_stop_breaks_only_from_lower_to_upper_case(text, expected):
    assert BasePhonemizer.remove_punctuation(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("16:30", "16:30"), ("3.5", "3.5"), ("1/2", "1/2"), ("10,4", "10,4"),
    ("a1:2b", "a1:2b"),
    ("x:1", "x1"), ("1:x", "1x"),
    ("/yes", "yes"), ("yes/", "yes"), ("yes/no/", "yes no"),
    ("EU:n", "EUn"), ("yes:no", "yesno"),
    ("yes: no", "yes no"), ("yes :no", "yes no"),
    ("a (b) c", "a b c"),
    ("don't", "don't"), ("COVID-19", "COVID 19"), ("Lisboa\u2013Porto", "Lisboa Porto"),
    ("flew-slowly", "flew-slowly"),
])
def test_other_text_is_unchanged(text, expected):
    assert BasePhonemizer.remove_punctuation(text) == expected

