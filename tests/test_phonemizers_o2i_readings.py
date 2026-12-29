"""The orthography2ipa phonemizer reads the words of a word readings file.

The expected IPA of each test is the string in the file, or the reading of the
rules alone, never the output of the backend under test.
"""
import json
import tempfile
import unittest
from pathlib import Path

import orthography2ipa

from scriptconv.phonemizers import Phonemizer, get_phonemizer
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer

# ⟨fiets⟩ and ⟨het⟩ get sounds here that no Dutch reading gives, so a match proves the file was read.
READINGS = {
    "language": "nl-NL",
    "stress": {"cliticless_words": ["de", "het", "op"]},
    "exceptions": {"het": "ɦut"},
    "lexicon": {"fiets": "ˈfutsu"},
}


def rules(word: str) -> str:
    """The reading of the Dutch rules alone."""
    return orthography2ipa.G2P("nl-NL", pipeline=orthography2ipa.Pipeline(lexicon={})).transcribe(word)


class TestWordReadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.path = Path(cls.dir.name) / "pronunciation.json"
        cls.path.write_text(json.dumps(READINGS, ensure_ascii=False), encoding="utf-8")
        cls.backend = Orthography2IPAPhonemizer(model=str(cls.path))

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def test_a_lexicon_word_reads_as_the_file_says(self):
        self.assertNotEqual(rules("fiets"), "ˈfutsu")
        self.assertEqual(self.backend.phonemize_string("fiets", "nl-NL"), "ˈfutsu")

    def test_an_exception_reads_as_the_file_says(self):
        self.assertNotEqual(rules("het"), "ɦut")
        self.assertEqual(self.backend.phonemize_string("het", "nl-NL"), "ɦut")

    def test_a_word_outside_the_file_reads_by_the_rules(self):
        self.assertEqual(self.backend.phonemize_string("tafel", "nl-NL"), rules("tafel"))

    def test_the_stress_fields_replace_those_of_the_spec(self):
        # the spec stresses ⟨op⟩, and the file lists it as a word that takes no stress
        self.assertNotIn("op", orthography2ipa.get("nl-NL").stress.cliticless_words)
        self.assertEqual(rules("op de tafel").split()[0], "ˈɔp")
        self.assertEqual(self.backend.phonemize_string("op de tafel", "nl-NL").split()[0], "ɔp")

    def test_another_language_keeps_the_packaged_data(self):
        stock = Orthography2IPAPhonemizer()
        self.assertEqual(self.backend.phonemize_string("berwick", "en-GB"),
                         stock.phonemize_string("berwick", "en-GB"))

    def test_the_registry_passes_the_file_as_the_model(self):
        backend = get_phonemizer(Phonemizer.ORTHOGRAPHY2IPA, model=str(self.path))
        self.assertEqual(backend.phonemize_string("fiets", "nl-NL"), "ˈfutsu")

    def test_an_empty_model_is_no_file(self):
        self.assertIsNone(get_phonemizer(Phonemizer.ORTHOGRAPHY2IPA, model="").readings)

    def test_a_file_without_language_is_refused(self):
        path = Path(self.dir.name) / "no_language.json"
        path.write_text(json.dumps({"lexicon": {}}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "language"):
            Orthography2IPAPhonemizer(model=str(path))


if __name__ == "__main__":
    unittest.main()
