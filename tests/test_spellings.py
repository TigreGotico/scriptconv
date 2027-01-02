"""``scriptconv.spellings``: the file format, the directory rule and the replacement."""
import logging
import re
import unicodedata
from unittest.mock import patch

import pytest

from scriptconv import Spellings


def write(directory, name, content):
    (directory / name).write_text(content, encoding="utf-8")


def test_from_path_skips_blank_lines_and_comments_and_splits_at_the_first_colon(tmp_path):
    write(tmp_path, "t.txt", "foo: fuh\n\n# a comment: no row\n  # indented: no row\nbar:bahr\nurl: a:b\ngone:\n")
    assert Spellings.from_path(tmp_path / "t.txt").replacements == {
        "foo": "fuh", "bar": "bahr", "url": "a:b", "gone": ""}


def test_from_path_keeps_the_words_as_written(tmp_path):
    write(tmp_path, "t.txt", "OpenVoiceOS: open voice O S\n")
    assert Spellings.from_path(str(tmp_path / "t.txt")).replacements == {"OpenVoiceOS": "open voice O S"}


@pytest.mark.parametrize("line", ["this line has no colon", ": no word"])
def test_from_path_skips_a_malformed_line_and_warns(tmp_path, caplog, line):
    write(tmp_path, "t.txt", f"foo: fuh\n{line}\nbar: bahr\n")
    with caplog.at_level(logging.WARNING, logger="scriptconv.spellings"):
        spellings = Spellings.from_path(tmp_path / "t.txt")
    assert spellings.replacements == {"foo": "fuh", "bar": "bahr"}
    assert "malformed" in caplog.text and line in caplog.text


def test_from_path_reads_a_file_with_a_byte_order_mark(tmp_path):
    (tmp_path / "t.txt").write_bytes("zzword: zed word\n".encode("utf-8-sig"))
    assert Spellings.from_path(tmp_path / "t.txt").apply("say zzword") == "say zed word"


def test_the_full_tag_wins_over_the_primary_language(tmp_path):
    write(tmp_path, "en.txt", "tomato: generic\nfoo: only primary\n")
    write(tmp_path, "en-US.txt", "tomato: american\n")
    assert Spellings.from_dir(tmp_path, "en-US").replacements == {"tomato": "american", "foo": "only primary"}
    assert Spellings.from_dir(tmp_path, "en_US").replacements["tomato"] == "american"
    assert Spellings.from_dir(tmp_path, "en-GB").replacements["tomato"] == "generic"


def test_a_file_name_in_lower_case_is_found(tmp_path):
    write(tmp_path, "en-us.txt", "tomato: american\n")
    assert Spellings.from_dir(tmp_path, "en-US").replacements == {"tomato": "american"}


def test_the_name_as_given_comes_before_the_lower_case_name(tmp_path):
    write(tmp_path, "en-US.txt", "tomato: as given\n")
    write(tmp_path, "en-us.txt", "tomato: lower\n")
    assert Spellings.from_dir(tmp_path, "en-US").replacements == {"tomato": "as given"}


def test_a_language_with_one_file_only(tmp_path):
    write(tmp_path, "xx.txt", "hello: bonjour\n")
    assert Spellings.from_dir(str(tmp_path), "xx-YY").replacements == {"hello": "bonjour"}


def test_a_word_of_a_later_file_replaces_an_earlier_one_that_differs_in_case(tmp_path):
    write(tmp_path, "en.txt", "OpenVoiceOS: primary\n")
    write(tmp_path, "en-US.txt", "openvoiceos: full tag wins\n")
    spellings = Spellings.from_dir(tmp_path, "en-US")
    assert spellings.replacements == {"openvoiceos": "full tag wins"}
    assert spellings.apply("I use OpenVoiceOS daily") == "I use full tag wins daily"


def test_words_that_casefold_joins_but_the_match_does_not_stay_apart(tmp_path):
    write(tmp_path, "de.txt", "Straße: Schtrasse\n")
    write(tmp_path, "de-DE.txt", "STRASSE: Strasse\n")
    spellings = Spellings.from_dir(tmp_path, "de-DE")
    assert spellings.replacements == {"Straße": "Schtrasse", "STRASSE": "Strasse"}
    assert spellings.apply("die Straße, die strasse") == "die Schtrasse, die Strasse"


def test_the_last_row_wins_among_rows_that_differ_in_case(tmp_path):
    write(tmp_path, "t.txt", "foo: one\nFoo: two\nfoo: three\n")
    assert Spellings.from_path(tmp_path / "t.txt").apply("FOO") == "three"


def test_a_file_that_is_not_utf8_is_skipped_and_the_other_file_stays(tmp_path, caplog):
    write(tmp_path, "en.txt", "foo: fuh\n")
    (tmp_path / "en-US.txt").write_bytes(b"caf\xe9: kafay\n")
    with caplog.at_level(logging.WARNING, logger="scriptconv.spellings"):
        spellings = Spellings.from_dir(tmp_path, "en-US")
    assert spellings.replacements == {"foo": "fuh"}
    assert "not UTF-8" in caplog.text and "en-US.txt" in caplog.text


@pytest.mark.parametrize("directory", ["", "nowhere"])
def test_no_file_for_the_language_gives_an_empty_table(tmp_path, directory):
    write(tmp_path, "fr.txt", "foo: fuh\n")
    spellings = Spellings.from_dir(tmp_path / directory, "en-US")
    assert spellings.replacements == {}
    assert spellings.apply("foo") == "foo"


def test_the_match_ignores_case_and_the_spelling_is_literal():
    assert Spellings({"Thalovant": r"Ta\1 \g<0>"}).apply("Say THALOVANT now") == r"Say Ta\1 \g<0> now"


def test_the_longest_word_wins():
    spellings = Spellings({"New": "Nu", "New York": "Noo Yawk"})
    assert spellings.apply("New York is new") == "Noo Yawk is Nu"
    assert spellings.apply("New Yorker") == "Nu Yorker"


def test_a_spelling_is_not_matched_again():
    assert Spellings({"cat": "big dog", "dog": "hound"}).apply("cat and dog") == "big dog and hound"


@pytest.mark.parametrize("word, text, expected", [
    ("C++", "I write C++.", "I write X."),
    ("St.", "on St. Paul", "on X Paul"),
    ("AT&T", "call at&t now", "call X now"),
    (".NET", "use .NET here", "use X here"),
])
def test_a_word_with_a_mark_at_its_edge(word, text, expected):
    assert Spellings({word: "X"}).apply(text) == expected


@pytest.mark.parametrize("text", ["cabin", "scab", "cab2", "a_cab"])
def test_no_match_inside_a_longer_word(text):
    assert Spellings({"cab": "X"}).apply(text) == text


def test_a_word_next_to_punctuation_and_at_the_ends_of_the_text():
    assert Spellings({"cab": "X"}).apply('cab, (cab) "cab"? cab-cab') == 'X, (X) "X"? X-X'


@pytest.mark.parametrize("word, text, expected", [
    ("Привет", "ну ПРИВЕТ, приветы", "ну X, приветы"),
    ("οδός", "ΟΔΌΣ Ερμού, οδός.", "X Ερμού, X."),
    ("नमस्ते", "जी नमस्ते।", "जी X।"),
])
def test_non_latin_words(word, text, expected):
    assert Spellings({word: "X"}).apply(text) == expected


def test_the_text_and_the_table_are_not_normalised():
    nfc = unicodedata.normalize("NFC", "café")
    nfd = unicodedata.normalize("NFD", "café")
    assert Spellings({nfc: "X"}).apply(f"{nfc} {nfd}") == f"X {nfd}"
    assert Spellings({nfd: "X"}).apply(f"{nfc} {nfd}") == f"{nfc} X"


@pytest.mark.parametrize("word, text", [
    ("cafe", unicodedata.normalize("NFD", "café")),  # the mark follows the word
    ("क", "का"),  # a vowel sign follows the letter
    ("क", "काक"),  # the second letter follows a vowel sign
    ("fe", unicodedata.normalize("NFD", "éfe")),  # the word follows a mark
])
def test_a_combining_mark_is_part_of_its_word(word, text):
    assert Spellings({word: "X"}).apply(text) == text


def test_a_word_that_ends_in_a_combining_mark_matches():
    nfd = unicodedata.normalize("NFD", "café")
    assert Spellings({nfd: "X", "क": "Y"}).apply(f"a {nfd}, क.") == "a X, Y."


def test_a_match_that_casefold_does_not_find_stays_as_written():
    # IGNORECASE matches the dotted capital I with "i"; casefold() gives two characters for it
    assert re.fullmatch("kim", "KİM", re.IGNORECASE)
    assert Spellings({"kim": "X"}).apply("KİM kim") == "KİM X"


def test_an_empty_table_compiles_nothing():
    with patch("scriptconv.spellings.re.compile", side_effect=AssertionError("compiled")):
        assert Spellings({}).apply("any text") == "any text"


def test_the_pattern_is_compiled_once():
    spellings = Spellings({"foo": "fuh", "bar": "bahr"})
    with patch("scriptconv.spellings.re.compile", wraps=re.compile) as compile_:
        assert [spellings.apply("foo bar") for _ in range(3)] == ["fuh bahr"] * 3
    assert compile_.call_count == 1


NFD_E = unicodedata.normalize("NFD", "é")
NFD_C = unicodedata.normalize("NFD", "ć")
NFD_B = "b\u0301"


@pytest.mark.parametrize("table, text, expected", [
    ({"a": "X", "a b": "Y"}, f"a {NFD_B}", f"X {NFD_B}"),  # a mark follows the longer word
    ({"a b c": "X", "b": "Y"}, f"a b {NFD_C}", f"a Y {NFD_C}"),  # a word inside the longer word
    ({"fe fi": "X", "fi": "Y"}, f"{NFD_E}fe fi", f"{NFD_E}fe Y"),  # a mark comes before the longer word
    ({"राम": "RAM", "राम कुमार": "RAMKUMAR"}, "राम कुमारी", "RAM कुमारी"),
    ({"राम": "RAM", "राम कुमार": "RAMKUMAR"}, "राम कुमार है", "RAMKUMAR है"),
    ({"ısı var": "X", "isi": "Y"}, "isi var", "Y var"),  # the longer word matches, and its lookup misses
    ({"istanbul boğazı": "X", "boğazı": "Y"}, "İstanbul Boğazı", "İstanbul Y"),
])
def test_a_longer_word_that_does_not_apply_leaves_the_shorter_words(table, text, expected):
    assert Spellings(table).apply(text) == expected


def test_dotted_and_dotless_i_are_two_words():
    assert Spellings({"ısı": "X", "isi": "Y"}).apply("ısı isi") == "X Y"


def test_the_lookup_folds_a_final_sigma():
    assert Spellings({"ΟΔΟΣ": "X"}).apply("οδοσ οδος") == "X X"


@pytest.mark.parametrize("table", [{"": "X"}, {"": "X", "a": "Y"}])
def test_an_empty_word_replaces_nothing(table):
    assert Spellings(table).apply("a, b.") == ("Y, b." if "a" in table else "a, b.")


@pytest.mark.parametrize("lang", ["", "../other", "..\\other", "other/fr", "/etc/fr"])
def test_a_language_that_is_not_a_file_name_gives_an_empty_table(tmp_path, lang):
    (tmp_path / "in").mkdir()
    for name in ("other.txt", ".txt", "fr.txt"):
        write(tmp_path, name, "foo: fuh\n")
    assert Spellings.from_dir(tmp_path / "in", lang).replacements == {}
    assert Spellings.from_dir(tmp_path, lang).replacements == {}


def test_a_tag_of_three_letters_is_its_own_primary_language(tmp_path):
    write(tmp_path, "mwl.txt", "foo: fuh\n")
    write(tmp_path, "mw.txt", "foo: no\n")
    assert Spellings.from_dir(tmp_path, "mwl-PT").replacements == {"foo": "fuh"}


def test_a_directory_with_the_name_of_a_table_is_no_table(tmp_path):
    (tmp_path / "es.txt").mkdir()
    assert Spellings.from_dir(tmp_path, "es").replacements == {}


def test_from_path_strips_the_space_before_the_colon(tmp_path):
    write(tmp_path, "t.txt", "foo : fuh\n")
    assert Spellings.from_path(tmp_path / "t.txt").replacements == {"foo": "fuh"}


@pytest.mark.parametrize("table, text, expected", [
    # three words at one place: a mark follows the first, and the cut of the second is inside a word
    ({"ab cd": "X", "ab c": "Y", "ab": "Z"}, "ab cd\u0301", "Z cd\u0301"),
    ({"ab_": "X", "ab": "Y"}, "ab_\u0301", "ab_\u0301"),  # the cut of the shorter word is before `_`
    ({"a+": "X", "a": "Y"}, "a+\u0301", "Y+\u0301"),  # the shorter word is one character shorter
    ({"(a b": "X", "a": "Y"}, "(a b\u0301", "(Y b\u0301"),  # the next word starts one character later
    ({"a+": "X", "-b": "Y"}, "a+-b", "XY"),  # a word starts where the word before it ends
    ({"a b": "", "a": "X"}, "x a b y", "x  y"),  # an empty spelling is a row
])
def test_the_search_at_a_place_and_after_it(table, text, expected):
    assert Spellings(table).apply(text) == expected


@pytest.mark.parametrize("word, text", [
    ("می", "می\u200cخواهم"),  # ZWNJ after the word
    ("خواهم", "می\u200cخواهم"),  # ZWNJ before the word
    ("क", "क\u200dष"),  # ZWJ after the letter
    ("👩", "👩\u200d💻"),
])
def test_a_joiner_is_part_of_its_word(word, text):
    assert Spellings({word: "X"}).apply(text) == text
    assert Spellings({text: "X"}).apply(f"a {text}.") == "a X."


@pytest.mark.parametrize("lang", ["C:secret", "fr.", "..", "-", "fr-", "fr--CA", "fr CA", "fr\n"])
def test_a_language_that_is_no_tag_gives_an_empty_table(tmp_path, lang):
    for name in (f"{lang}.txt", "fr.txt", ".txt", "secret.txt"):
        try:
            write(tmp_path, name, "foo: fuh\n")
        except OSError:
            pass
    assert Spellings.from_dir(tmp_path, lang).replacements == {}


@pytest.mark.parametrize("lang", ["pt_BR.UTF-8", "fr-", "fré", ""])
def test_a_language_that_is_no_tag_gives_one_warning(tmp_path, caplog, lang):
    write(tmp_path, "pt.txt", "foo: fuh\n")
    write(tmp_path, "fr.txt", "foo: fuh\n")
    with caplog.at_level(logging.WARNING, logger="scriptconv.spellings"):
        assert Spellings.from_dir(tmp_path, lang).replacements == {}
    assert [record.getMessage() for record in caplog.records] == [
        f"No spellings file is read for {lang!r}: it is not a language tag"]


def test_a_language_tag_with_no_file_gives_no_warning(tmp_path, caplog):
    with caplog.at_level(logging.WARNING, logger="scriptconv.spellings"):
        assert Spellings.from_dir(tmp_path, "fr-CA").replacements == {}
    assert caplog.records == []


@pytest.mark.parametrize("lang, names", [
    ("es-419", ["es.txt", "es-419.txt"]),  # a region of digits
    ("zh-Hant-TW", ["zh.txt", "zh-Hant-TW.txt"]),  # three parts: the primary language and the full tag, no file between
    ("zh_Hant_TW", ["zh.txt", "zh-Hant-TW.txt"]),
])
def test_the_files_of_a_tag_with_digits_or_three_parts(tmp_path, lang, names):
    write(tmp_path, names[0], "foo: first\nbar: bah\n")
    write(tmp_path, names[1], "foo: second\n")
    write(tmp_path, "zh-Hant.txt", "foo: between\nbaz: no\n")
    assert Spellings.from_dir(tmp_path, lang).replacements == {"foo": "second", "bar": "bah"}


def test_a_zero_width_space_ends_a_word():
    # U+200B is a place where a line can break, as between two Thai words
    assert Spellings({"cab": "X"}).apply("cab\u200bin \u200bcab") == "X\u200bin \u200bX"


@pytest.mark.parametrize("word, text", [
    ("cab", "cab\u00adin"),  # soft hyphen after the word
    ("in", "cab\u00adin"),  # soft hyphen before the word
    ("cab", "cab\u2060in"),  # word joiner
    ("in", "cab\u2060in"),
    ("\U0001f44d", "\U0001f44d\U0001f3fb"),  # thumbs up with the first skin tone modifier
    ("\U0001f44d", "\U0001f44d\U0001f3fd"),
    ("\U0001f44d", "\U0001f44d\U0001f3ff"),  # the last one
])
def test_a_soft_hyphen_a_word_joiner_and_a_skin_tone_are_part_of_their_word(word, text):
    assert Spellings({word: "X"}).apply(text) == text
    assert Spellings({text: "X"}).apply(f"a {text}.") == "a X."


@pytest.mark.parametrize("after", ["\U0001f3fa", "\U0001f400", "\U0001f600"])
def test_an_emoji_that_is_no_skin_tone_ends_a_word(after):
    # the code points before and after the five modifiers, and a face
    assert Spellings({"\U0001f44d": "X", "cab": "Y"}).apply(f"\U0001f44d{after} cab{after}") == f"X{after} Y{after}"


def test_a_word_after_an_emoji_with_a_skin_tone_matches():
    assert Spellings({"cab": "X"}).apply("\U0001f44d\U0001f3fdcab") == "\U0001f44d\U0001f3fdX"
