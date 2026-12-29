"""``FrontendConfig.corrections`` changes what the engine reads and writes, and nothing else."""
import pytest

from scriptconv.frontend import Corrections, FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers import Alphabet, Phonemizer
from scriptconv.phonemizers.base import BasePhonemizer, StageError


class Engine(BasePhonemizer):
    """Phonemes are the characters of the text. It records what the engine reads."""

    def __init__(self):
        super().__init__(Alphabet.IPA)
        self.read = []

    def phonemize_string(self, text, lang):
        self.read.append(text)
        return text


class WholeText(Engine):
    reads_whole_text = True


CLOSE = Corrections(respell=lambda text, voice: text.replace("close the", "cloze the"))


def frontend(corrections, **config):
    return TextFrontend(FrontendConfig("en-US", corrections=corrections, **config), Engine())


def flat(frontend, text, stages=None):
    return "".join(frontend.phonemize_flat(text, stages))


def test_no_corrections_give_the_phonemes_of_the_engine():
    assert flat(frontend(None), "Please close the door.") == "Please close the door"


def test_the_engine_reads_the_respelled_text_and_the_segment_keeps_the_written_one():
    corrected = frontend(CLOSE)
    segment, = corrected.segments("Please close the door.")
    assert "".join(segment.phonemes) == "Please cloze the door"
    assert segment.text == "Please close the door."
    assert corrected.backend.read == ["Please cloze the door"]
    assert corrected.prepare("Please close the door.") == "Please close the door."


@pytest.mark.parametrize("chunk", ["sentence", "clause", "paragraph", "none"])
def test_every_chunk_size_is_corrected(chunk):
    assert flat(frontend(CLOSE), "Hi, close the door. Then close the lid.", Stages(chunk=chunk)) == (
        "Hi cloze the door Then cloze the lid")


def test_the_phonemes_are_corrected_after_the_engine_with_the_respelled_text():
    seen = []

    def correct(text, phonemes, voice):
        seen.append((text, phonemes))
        return phonemes.replace("door", "dOOr!")

    corrected = frontend(Corrections(CLOSE.respell, correct), keep_punctuation=True)
    assert flat(corrected, "Please close the door, now.") == "Please cloze the dOOr!, now."
    assert seen == [("Please cloze the door, now.", "Please cloze the door, now.")]


def test_a_block_is_not_corrected():
    assert flat(frontend(CLOSE), "Now close the lid [[close the]] end") == "Now cloze the lid close the end"


def test_the_functions_get_the_name_that_the_backend_gives_to_the_language():
    class Renamed(Engine):
        @classmethod
        def get_lang(cls, target_lang):
            return "voice-" + target_lang.lower()

    voices = []
    corrections = Corrections(lambda text, voice: voices.append(voice) or text,
                              lambda text, phonemes, voice: voices.append(voice) or phonemes)
    TextFrontend(FrontendConfig("en-US", corrections=corrections), Renamed()).phonemize("Hi")
    assert voices == ["voice-en-us", "voice-en-us"]


@pytest.mark.parametrize("name", ["respell", "correct"])
def test_a_failed_correction_follows_the_failure_policy(name):
    def fail(*_):
        raise RuntimeError("broken")

    corrections = Corrections(**{name: fail})
    assert flat(frontend(corrections), "Hi there") == "Hi there"
    with pytest.raises(StageError, match=f"{name} failed"):
        frontend(corrections, strict=True).phonemize("Hi there")


def test_a_whole_text_backend_takes_no_corrections():
    with pytest.raises(ValueError, match="WholeText reads whole text"):
        TextFrontend(FrontendConfig("en-US", corrections=CLOSE), WholeText())


def test_the_identity_names_the_corrections():
    def revision(corrections):
        return TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, corrections=corrections)).identity().revision

    assert revision(None) is not None
    assert revision(Corrections(CLOSE.respell, revision="words==1.0")) == revision(None) + ";words==1.0"
    assert revision(CLOSE) is None
