"""``Phonemizer.PAWP`` resolves to the PAWP-TTS backend of scriptconv-copyleft."""
from scriptconv.phonemizers import Phonemizer
from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY


def test_the_member_names_the_copyleft_class():
    assert Phonemizer("pawp") is Phonemizer.PAWP
    assert PHONEMIZER_REGISTRY[Phonemizer.PAWP] == (
        "scriptconv_copyleft.phonemizers.pawp", "PawpPhonemizer", "espeak")
