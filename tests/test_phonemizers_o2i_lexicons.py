"""The orthography2ipa phonemizer gives its own engine the packaged o2i-lexicons.

The expected IPA is read from the o2i-lexicons data files, not from engine
output. Only some en-GB entries carry a stress mark, so both sides are compared
with their stress marks removed. ⟨berwick⟩ is an en-GB exception and ⟨beignet⟩
an en-GB patch, and the rules alone read both in another way.
"""
import subprocess
import sys
import textwrap
import unittest

import o2i_lexicons
import orthography2ipa
import pytest

from scriptconv.phonemizers.enums import Phonemizer
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer
from scriptconv.phonemizers.registry import get_phonemizer

STRESS = str.maketrans("", "", "ˈˌ")
EXCEPTION = "berwick"
PATCH = "beignet"


def entry(path, word: str) -> str:
    """The sounds that the TSV file at *path* lists for *word*, with no stress mark."""
    for line in path.read_text(encoding="utf-8").splitlines():
        key, _, ipa = line.partition("\t")
        if key == word:
            return ipa.translate(STRESS)
    raise LookupError(f"{word!r} is not in {path}")


def rules(code: str, word: str) -> str:
    """The reading of the orthography2ipa rules alone."""
    return orthography2ipa.G2P(code, pipeline=orthography2ipa.Pipeline(lexicon={})).transcribe(word)


class TestPackagedLexicons(unittest.TestCase):
    def test_default_uses_the_packaged_exceptions(self):
        expected = entry(o2i_lexicons.tsv_path("en-GB"), EXCEPTION)
        out = Orthography2IPAPhonemizer().phonemize_string(EXCEPTION, "en-GB")
        self.assertEqual(out.translate(STRESS), expected.translate(STRESS))
        self.assertNotEqual(rules("en-GB", EXCEPTION).translate(STRESS), expected.translate(STRESS))

    def test_default_uses_the_packaged_patches(self):
        expected = entry(o2i_lexicons.patch_tsv_path("en-GB"), PATCH)
        out = Orthography2IPAPhonemizer().phonemize_string(PATCH, "en-GB")
        self.assertEqual(out.translate(STRESS), expected.translate(STRESS))
        self.assertNotEqual(rules("en-GB", PATCH).translate(STRESS), expected.translate(STRESS))

    def test_bare_english_tag_uses_the_packaged_lexicon(self):
        expected = entry(o2i_lexicons.tsv_path("en-GB"), EXCEPTION)
        out = Orthography2IPAPhonemizer().phonemize_string(EXCEPTION, "en")
        self.assertEqual(out.translate(STRESS), expected.translate(STRESS))

    def test_a_regional_tag_inherits_the_national_lexicon(self):
        # The spec pt-PT-x-coimbra has the lexicon_base pt-PT and no row of its own for this word.
        expected = entry(o2i_lexicons.tsv_path("pt-PT"), "croissant")
        self.assertNotEqual(rules("pt-PT-x-coimbra", "croissant").translate(STRESS), expected)
        out = Orthography2IPAPhonemizer().phonemize_string("croissant", "pt-PT-x-coimbra")
        self.assertEqual(out.translate(STRESS), expected)

    def test_the_engine_holds_the_packaged_fragments(self):
        for code in ("nl-NL", "it-IT", "en-GB", "pt-PT"):
            with self.subTest(code=code):
                fragments = Orthography2IPAPhonemizer()._engine(code, code).pipeline.fragments
                self.assertEqual(tuple(fragments), orthography2ipa.packaged_fragments(code))
        self.assertEqual(tuple(Orthography2IPAPhonemizer(packaged_lexicons=False)._engine("nl-NL", "nl-NL")
                               .pipeline.fragments), ())

    def test_a_compound_that_no_lexicon_lists_keeps_the_sounds_of_its_parts(self):
        # INT: functie [ˈfʏŋksi], machine [maːˈʃinə], geld [χɛlt].
        out = Orthography2IPAPhonemizer()
        for word, sound in (("functiegroep", "ksi"), ("machinebouw", "ʃin"), ("collegegeldavond", "χɛld")):
            with self.subTest(word=word):
                self.assertNotIn(word, orthography2ipa.packaged_lexicon("nl-NL", patches=True))
                self.assertIn(sound, out.phonemize_string(word, "nl-NL"))

    def test_off_uses_the_rules_only(self):
        off = Orthography2IPAPhonemizer(packaged_lexicons=False)
        for word in (EXCEPTION, PATCH):
            self.assertEqual(off.phonemize_string(word, "en-GB"), rules("en-GB", word))

    def test_the_lexicon_does_not_leak_to_other_engines(self):
        # A fresh process, so that no other test's state is in play.
        script = textwrap.dedent(f"""
            import orthography2ipa
            from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer
            rules = orthography2ipa.G2P(
                "en-GB", pipeline=orthography2ipa.Pipeline(lexicon={{}}))
            Orthography2IPAPhonemizer().phonemize_string({EXCEPTION!r}, "en-GB")
            assert orthography2ipa.available_lexicon_codes() == [], \\
                orthography2ipa.available_lexicon_codes()
            plain = orthography2ipa.G2P("en-GB").transcribe({EXCEPTION!r})
            assert plain == rules.transcribe({EXCEPTION!r}), plain
        """)
        run = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_language_without_a_packaged_lexicon_uses_the_rules(self):
        self.assertNotIn("eu", orthography2ipa.packaged_lexicon_sources())
        out = Orthography2IPAPhonemizer().phonemize_string("Kaixo", "eu")
        self.assertEqual(out, rules("eu", "Kaixo"))

    def test_registry_forwards_the_key(self):
        from scriptconv.phonemizers import Phonemizer, get_phonemizer
        off = get_phonemizer(Phonemizer.ORTHOGRAPHY2IPA, packaged_lexicons=False)
        self.assertFalse(off.packaged_lexicons)
        self.assertTrue(get_phonemizer(Phonemizer.ORTHOGRAPHY2IPA).packaged_lexicons)

    def test_get_lang_never_caches_an_unsupported_language(self):
        from scriptconv.phonemizers import UnsupportedLanguageError
        from scriptconv.phonemizers.o2ipa import _KNOWN_SPECS

        known_before = _KNOWN_SPECS.copy()
        _KNOWN_SPECS.clear()
        self.addCleanup(_KNOWN_SPECS.update, known_before)
        for call in range(2):
            with self.subTest(call=call):
                with self.assertRaises(UnsupportedLanguageError):
                    Orthography2IPAPhonemizer.get_lang("xx")


if __name__ == "__main__":
    unittest.main()


def test_the_backend_takes_no_file_of_word_readings(tmp_path):
    """Every word comes from the rules of orthography2ipa or from the packaged lexicons."""
    readings = tmp_path / "pronunciation.json"
    readings.write_text('{"language": "nl-NL", "lexicon": {"fiets": "ˈfiːts"}}', encoding="utf-8")
    with pytest.raises(ValueError, match="cannot take model="):
        get_phonemizer(Phonemizer.ORTHOGRAPHY2IPA, model=str(readings))
