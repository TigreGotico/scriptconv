"""One strict xfail for each open defect issue. A fix removes its marker."""
import pytest

from scriptconv.frontend import FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers import Alphabet, GraphemePhonemizer, Phonemizer, get_phonemizer


def known(issue: int, why: str):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"issue #{issue}: {why}")


def chunks(frontend, text):
    return [list(chunk) for chunk in frontend.phonemize(text)]


@known(536, "a backend that cannot emit the requested alphabet returns IPA instead of raising ValueError")
def test_tugaphone_refuses_the_arpa_alphabet():
    pytest.importorskip("tugaphone")
    try:
        get_phonemizer(Phonemizer.TUGAPHONE, Alphabet.ARPA)
        outcome = "returned a phonemizer"
    except ValueError:
        outcome = "ValueError"
    assert outcome == "ValueError"


@known(299, "a block in the middle of a sentence splits it into two chunks")
def test_a_block_does_not_end_a_sentence():
    frontend = TextFrontend(FrontendConfig("pt-PT", phonemizer=Phonemizer.GRAPHEMES, alphabet=Alphabet.UNICODE))
    assert chunks(frontend, "Olá [[x]] sim.") == [list("olá x sim")]
    assert chunks(frontend, "a [[b]] c d. e") == [list("a b c d"), ["e"]]


@known(296, "the grapheme backend drops a word-initial apostrophe")
def test_a_word_initial_apostrophe_stays():
    frontend = TextFrontend(FrontendConfig("st", stages=Stages(normalize=False)), backend=GraphemePhonemizer())
    assert chunks(frontend, "'Mè oa ka o pheha lijo.") == [list("'mè oa ka o pheha lijo")]
