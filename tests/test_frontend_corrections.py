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


class Hooked(Engine):
    accepted_hooks = frozenset({"normalize"})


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


@pytest.mark.parametrize("chunk, chunks", [
    ("clause", ["Hi", "cloze the door", "Then cloze the lid"]),
    ("sentence", ["Hi cloze the door", "Then cloze the lid"]),
    ("paragraph", ["Hi cloze the door Then cloze the lid"]),
    ("none", ["Hi cloze the door Then cloze the lid"]),
])
def test_every_chunk_size_is_corrected(chunk, chunks):
    read = frontend(CLOSE).phonemize("Hi, close the door. Then close the lid.", Stages(chunk=chunk))
    assert ["".join(phonemes) for phonemes in read] == chunks


def test_the_phonemes_are_corrected_after_the_engine_with_the_respelled_text():
    seen = []

    def correct(text, phonemes, voice):
        seen.append((text, phonemes))
        return phonemes.replace("door", "dOOr!")

    corrected = frontend(Corrections(CLOSE.respell, correct), keep_punctuation=True)
    assert flat(corrected, "Please close the door, now.") == "Please cloze the dOOr!, now."
    assert seen == [("Please cloze the door, now.", "Please cloze the door, now.")]


@pytest.mark.parametrize("text, expected", [
    ("ha, no", ["hA, ", "no"]),
    ("ha, ha, no", ["hA, ", "hA, ", "no"]),
])
def test_a_correction_gets_the_space_after_the_last_mark_of_a_segment(text, expected):
    """A clause ends in its mark and a space, and a correction that names both must match there too."""
    seen = []

    def correct(text, phonemes, voice):
        seen.append(phonemes)
        return phonemes.replace("a, ", "A, ")

    read = frontend(Corrections(correct=correct), keep_punctuation=True).phonemize(text, Stages(chunk="clause"))
    assert ["".join(phonemes) for phonemes in read] == expected
    assert seen == [chunk.replace("A", "a") for chunk in expected]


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


@pytest.mark.parametrize("result", [None, 3, ["H", "i"], b"Hi"], ids=["None", "an int", "a list", "bytes"])
@pytest.mark.parametrize("name", ["respell", "correct"])
def test_a_correction_whose_result_is_no_text_follows_the_failure_policy(name, result):
    corrections = Corrections(**{name: lambda *_: result})
    assert flat(frontend(corrections), "Hi there") == "Hi there"
    with pytest.raises(StageError, match=f"{name} failed"):
        frontend(corrections, strict=True).phonemize("Hi there")


@pytest.mark.parametrize("backend, reason", [
    (WholeText, "WholeText reads whole text"),
    (Hooked, "Hooked runs text stages inside its engine"),
])
def test_a_backend_whose_engine_text_is_not_seen_takes_no_corrections(backend, reason):
    with pytest.raises(ValueError, match=reason):
        TextFrontend(FrontendConfig("en-US", corrections=CLOSE), backend())
    TextFrontend(FrontendConfig("en-US"), backend())


def test_the_positional_arguments_of_the_configuration_keep_their_places():
    config = FrontendConfig("tw", None, Alphabet.IPA, None, Stages(), None, "lfn", True, True, 5)
    assert (config.phonemizer_lang, config.keep_punctuation, config.strict, config.whole_text_limit,
            config.corrections) == ("lfn", True, True, 5, None)


def test_the_identity_names_the_corrections():
    def revision(corrections):
        return TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, corrections=corrections)).identity().revision

    assert revision(None) is not None
    assert revision(Corrections(CLOSE.respell, revision="words==1.0")) == revision(None) + ";words==1.0"
    assert revision(CLOSE) is None


@pytest.mark.parametrize("config", [{}, {"stages": Stages(casing=str.lower)}, {"normalizer": lambda text, lang: text}])
def test_the_identity_tells_corrected_phonemes_from_others(config):
    def identity(corrections):
        return TextFrontend(FrontendConfig("en-US", Phonemizer.GRAPHEMES, corrections=corrections, **config)).identity()

    plain, unnamed, named = map(identity, (None, CLOSE, Corrections(CLOSE.respell, revision="words==1.0")))
    assert (plain.corrections, unnamed.corrections, named.corrections) == (None, "", "words==1.0")
    assert "corrections" in plain.differs_from(unnamed)
    assert "corrections" in plain.differs_from(named) and "corrections" in unnamed.differs_from(named)
