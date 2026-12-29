"""The orthography2ipa phonemizer reads the words of a word readings file.

The expected IPA of each test is the string in the file, or the reading of the
rules alone, never the output of the backend under test.
"""
import dataclasses
import hashlib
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

    def test_a_word_of_the_packaged_lexicon_reads_by_the_rules(self):
        # the packaged lexicon and the rules read ⟨aalbes⟩ in two ways
        self.assertNotEqual(Orthography2IPAPhonemizer().phonemize_string("aalbes", "nl-NL"), rules("aalbes"))
        self.assertEqual(self.backend.phonemize_string("aalbes", "nl-NL"), rules("aalbes"))

    def test_the_packaged_fragments_read_no_word(self):
        # the packaged fragments move the stress of ⟨talentvol⟩
        fragments = orthography2ipa.G2P("nl-NL", pipeline=orthography2ipa.Pipeline(
            lexicon={}, fragments=orthography2ipa.packaged_fragments("nl-NL")))
        self.assertNotEqual(fragments.transcribe("talentvol"), rules("talentvol"))
        self.assertEqual(self.backend.phonemize_string("talentvol", "nl-NL"), rules("talentvol"))

    def test_an_exception_of_the_spec_stays(self):
        spec = orthography2ipa.get("nl-NL")
        reading = spec.word_exceptions["email"]
        plain = orthography2ipa.G2P("nl-NL", spec=dataclasses.replace(spec, word_exceptions={}),
                                    pipeline=orthography2ipa.Pipeline(lexicon={}))
        self.assertNotEqual(plain.transcribe("email"), reading)
        self.assertEqual(self.backend.phonemize_string("email", "nl-NL"), reading)

    def test_a_copy_with_hooks_reads_with_the_file_and_runs_the_hooks(self):
        hooked = self.backend.with_hooks(lambda lang: {"normalize": lambda text: text.replace("2", "twee")})
        self.assertEqual(hooked.phonemize_string("fiets 2", "nl-NL"), "ˈfutsu " + rules("twee"))

    def test_the_frontend_reads_with_the_file(self):
        from scriptconv.frontend import FrontendConfig, TextFrontend
        frontend = TextFrontend(FrontendConfig(lang="nl-NL", phonemizer=Phonemizer.ORTHOGRAPHY2IPA,
                                               model=str(self.path)))
        self.assertEqual("".join(frontend.phonemize_flat("fiets")), "ˈfutsu")

    def test_a_file_for_the_bare_language_serves_its_default_region(self):
        path = Path(self.dir.name) / "nl.json"
        path.write_text(json.dumps({**READINGS, "language": "nl"}, ensure_ascii=False), encoding="utf-8")
        self.assertEqual(Orthography2IPAPhonemizer(model=str(path)).phonemize_string("fiets", "nl-NL"), "ˈfutsu")

    def test_the_revision_names_the_entries_of_the_file_for_its_language_only(self):
        stock = Orthography2IPAPhonemizer()
        digest = hashlib.sha256(json.dumps(READINGS, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]
        revision = self.backend.identity("nl-NL").revision
        self.assertTrue(revision.endswith(f";o2i-readings=={digest}"), revision)
        # the packaged lexicon gives no phoneme of this language
        self.assertIn("o2i-lexicons==", stock.identity("nl-NL").revision)
        self.assertNotIn("o2i-lexicons==", revision)
        self.assertEqual(self.backend.identity("en-GB").revision, stock.identity("en-GB").revision)
        # the same entries in a file with another layout, at another path
        copy = Path(self.dir.name) / "copy.json"
        copy.write_text(json.dumps(dict(reversed(READINGS.items())), indent=4), encoding="utf-8")
        self.assertEqual(Orthography2IPAPhonemizer(model=str(copy)).identity("nl-NL").revision, revision)
        other = Path(self.dir.name) / "other.json"
        other.write_text(json.dumps({**READINGS, "lexicon": {"fiets": "ˈfits"}}, ensure_ascii=False), encoding="utf-8")
        self.assertNotEqual(Orthography2IPAPhonemizer(model=str(other)).identity("nl-NL").revision, revision)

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
