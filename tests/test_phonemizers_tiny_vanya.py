"""``Phonemizer.TINY_VANYA`` resolves to the Tiny Vanya backend of scriptconv-copyleft."""
from scriptconv.phonemizers import Phonemizer
from scriptconv.phonemizers.registry import PHONEMIZER_REGISTRY


def test_the_member_names_the_copyleft_class():
    assert Phonemizer("tiny_vanya") is Phonemizer.TINY_VANYA
    assert PHONEMIZER_REGISTRY[Phonemizer.TINY_VANYA] == (
        "scriptconv_copyleft.phonemizers.tiny_vanya", "TinyVanyaPhonemizer", "espeak")
