"""The runs of each chunk that reach the listener as nothing or as raw characters."""
import re
import sys
import threading

import pytest

pytest.importorskip("text2spoken")
pytest.importorskip("orthography2ipa")
pytest.importorskip("quebra_frases")

import text2spoken

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend, spoken_normalizer
from scriptconv.phonemizers import GraphemePhonemizer, Segment, UnreadRun, UnreadTextError
from scriptconv.phonemizers.base import BasePhonemizer
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer

pytestmark = pytest.mark.filterwarnings("ignore")


def frontend(backend, lang, normalizer=None, **config):
    return TextFrontend(FrontendConfig(lang=lang, normalizer=normalizer, **config), backend)


def runs(frontend, text, **kwargs):
    return [segment.unread for segment in frontend.segments(text, **kwargs)]


def assert_slices(segments):
    for segment in segments:
        for run in segment.unread:
            assert segment.text[run.start:run.end] == run.text


def test_the_normaliser_reports_a_form_it_leaves_as_written():
    kab = frontend(GraphemePhonemizer(), "kab-DZ", spoken_normalizer())
    (segment,) = kab.segments("yuɣ 1,5 n tmellalin")
    assert segment.unread == (UnreadRun("1,5", 4, 7, "normalizer"),)
    assert segment.text[4:7] == "1,5"
    assert runs(kab, "yuɣ n tmellalin") == [()]


def test_the_o2i_backend_reports_a_digit_run():
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    assert runs(en, "I have 15 apples") == [(UnreadRun("15", 7, 9, "backend"),)]


def test_o2i_reports_a_run_in_another_script():
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    assert runs(en, "see 你好 now") == [(UnreadRun("你好", 4, 6, "backend"),)]


def test_o2i_reports_nothing_for_a_clean_sentence():
    assert runs(frontend(Orthography2IPAPhonemizer(), "en-US"), "I have apples") == [()]


def test_a_digit_that_the_hook_reads_is_not_reported():
    en = frontend(Orthography2IPAPhonemizer(), "en-US", spoken_normalizer())
    assert runs(en, "I have 15 apples") == [()]


def test_a_digit_that_the_hook_leaves_is_reported_once_by_the_normaliser():
    kab = frontend(Orthography2IPAPhonemizer(), "kab-DZ", spoken_normalizer())
    (segment,) = kab.segments("yuɣ 1,5 n tmellalin")
    assert segment.unread == (UnreadRun("1,5", 4, 7, "normalizer"),)


def test_dizione_reports_letters_outside_the_latin_script():
    dizione = pytest.importorskip("scriptconv.phonemizers.dizione")
    en = frontend(dizione.DizionePhonemizer(), "en-US")
    (segment,) = en.segments("hello 你好 world")
    assert segment.text is None
    assert segment.unread == (UnreadRun("你好", 6, 8, "backend"),)
    assert runs(en, "hello 15 world") == [()]


def test_strict_mode_raises_with_the_run_texts():
    strict = frontend(Orthography2IPAPhonemizer(), "en-US", strict=True)
    with pytest.raises(UnreadTextError) as error:
        strict.phonemize("I have 15 apples")
    assert error.value.unread == ("15",)
    for call in (strict.phonemize_flat, lambda t: list(strict.phonemize_lazy(t)), lambda t: list(strict.segments(t))):
        with pytest.raises(UnreadTextError):
            call("I have 15 apples")
    assert runs(frontend(Orthography2IPAPhonemizer(), "en-US"), "I have 15 apples") == [
        (UnreadRun("15", 7, 9, "backend"),)]


@pytest.mark.parametrize("chunk", [Chunk.SENTENCE, Chunk.CLAUSE, Chunk.PARAGRAPH, Chunk.NONE])
@pytest.mark.parametrize("join_sentences", [False, True])
def test_a_run_keeps_its_slice_at_every_chunk_size(chunk, join_sentences):
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    text = "I have 15 apples, and 20 pears. You see 你好 there.\n\nThen 7 more."
    segments = list(en.segments(text, Stages(chunk=chunk), join_sentences=join_sentences))
    assert_slices(segments)
    assert [run.text for s in segments for run in s.unread] == ["15", "20", "你好", "7"]


def test_a_none_chunk_gives_the_runs_of_both_sentences_with_shifted_offsets():
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    (segment,) = en.segments("I have 15 apples. And 20 more.", Stages(chunk=Chunk.NONE))
    assert segment.text == "I have 15 apples. And 20 more."
    assert segment.unread == (UnreadRun("15", 7, 9, "backend"), UnreadRun("20", 22, 24, "backend"))


def test_a_block_is_never_scanned():
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    segments = list(en.segments("I have [[ 15 ]] apples and 9 pears.", Stages(chunk=Chunk.NONE)))
    assert_slices(segments)
    assert [run.text for s in segments for run in s.unread] == ["9"]


def test_two_threads_on_one_frontend_keep_their_own_runs():
    en = frontend(Orthography2IPAPhonemizer(), "en-US", spoken_normalizer())
    en.segments("warm up 1")
    inputs = ("I see 你好 now", "I see 世界 now")
    expected = ("你好", "世界")
    failures = []

    def work(index):
        for _ in range(200):
            found = [run.text for s in en.segments(inputs[index]) for run in s.unread]
            if found != [expected[index]]:
                failures.append(found)

    threads = [threading.Thread(target=work, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert failures == []


def test_a_clean_sentence_never_calls_the_normaliser_unread(monkeypatch):
    calls = []
    original = text2spoken.unread
    monkeypatch.setattr(text2spoken, "unread", lambda *args, **kwargs: calls.append(1) or original(*args, **kwargs))
    kab = frontend(GraphemePhonemizer(), "kab-DZ", spoken_normalizer())
    assert runs(kab, "yuɣ n tmellalin") == [()]
    assert calls == []
    assert runs(kab, "yuɣ 1,5 n tmellalin")[0][0].text == "1,5"
    assert calls == [1]


def test_the_base_backend_reports_nothing():
    assert GraphemePhonemizer().unread("I have 15 apples 你好", "en-US") == ()
    assert type(GraphemePhonemizer()).unread is BasePhonemizer.unread


def test_without_text2spoken_only_the_backend_runs_remain(monkeypatch):
    en = frontend(Orthography2IPAPhonemizer(), "en-US", spoken_normalizer())
    monkeypatch.setitem(sys.modules, "text2spoken", None)
    assert runs(en, "I have 15 apples 你好") == [(UnreadRun("你好", 17, 19, "backend"),)]
    plain = frontend(Orthography2IPAPhonemizer(), "en-US")
    assert runs(plain, "I have 15 apples 你好") == [(UnreadRun("15", 7, 9, "backend"), UnreadRun("你好", 17, 19, "backend"))]


class DropsDigits(GraphemePhonemizer):
    def unread(self, text, lang):
        return (UnreadRun("1,5", 4, 7, "backend"), UnreadRun("tmellalin", 10, 19, "backend"))


def test_a_stretch_that_both_sources_report_appears_once_as_normaliser():
    kab = frontend(DropsDigits(), "kab-DZ", spoken_normalizer())
    (segment,) = kab.segments("yuɣ 1,5 n tmellalin")
    assert segment.unread == (UnreadRun("1,5", 4, 7, "normalizer"), UnreadRun("tmellalin", 10, 19, "backend"))


def texts_of(segments):
    return [run.text for segment in segments for run in segment.unread]


@pytest.mark.parametrize("lang, text", [
    ("ku", "Silav tu çawa yî îro"),
    ("pa-PK", "آپ کیویں ہو"),
    ("zh", "nǐ hǎo"),
])
def test_text_that_the_engine_reads_is_no_run_even_in_another_script_than_the_table_says(lang, text):
    reader = frontend(Orthography2IPAPhonemizer(), lang)
    assert runs(reader, text) == [()]
    strict = frontend(Orthography2IPAPhonemizer(), lang, strict=True)
    assert strict.phonemize(text)


def test_the_engine_confirms_a_candidate_run():
    ja = frontend(Orthography2IPAPhonemizer(), "ja")
    assert runs(ja, "日本語です カタカナ") == [(UnreadRun("日本語", 0, 3, "backend"),)]
    sr = frontend(Orthography2IPAPhonemizer(), "sr")
    assert runs(sr, "zdravo svete") == [()]
    assert runs(sr, "здраво свете") == [()]


BLOCKS = "First 你好 here. [[x1]] Second 世界 there. [[x2]] Third 안녕 end."


@pytest.mark.parametrize("chunk", [Chunk.SENTENCE, Chunk.CLAUSE])
def test_a_whole_text_run_stays_off_a_block_segment(chunk):
    dizione = pytest.importorskip("scriptconv.phonemizers.dizione")
    en = frontend(dizione.DizionePhonemizer(), "en-US")
    segments = list(en.segments(BLOCKS, Stages(chunk=chunk)))
    assert texts_of(segments) == ["你好", "世界", "안녕"]
    assert all(segment.text is None for segment in segments if segment.unread)


@pytest.mark.parametrize("chunk", [Chunk.PARAGRAPH, Chunk.NONE])
def test_a_joined_whole_text_keeps_the_runs_of_every_piece(chunk):
    dizione = pytest.importorskip("scriptconv.phonemizers.dizione")
    en = frontend(dizione.DizionePhonemizer(), "en-US")
    (segment,) = en.segments(BLOCKS, Stages(chunk=chunk))
    assert segment.text is None
    assert [run.text for run in segment.unread] == ["你好", "世界", "안녕"]


@pytest.mark.parametrize("text, expected", [
    ("Hello, 7, world.", ["7"]),
    ("Hello, 7.", ["7"]),
    ("42 … $5 42 see", ["42", "5", "42"]),
])
def test_a_clause_with_no_phonemes_gives_its_run_to_a_neighbour(text, expected):
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    for chunk in Chunk:
        segments = list(en.segments(text, Stages(chunk=chunk)))
        assert_slices(segments)
        assert texts_of(segments) == expected


def test_a_clause_run_moves_to_the_next_clause_text():
    en = frontend(Orthography2IPAPhonemizer(), "en-US")
    segments = list(en.segments("Hello, 7, world.", Stages(chunk=Chunk.CLAUSE)))
    assert [(s.text, s.unread) for s in segments] == [
        ("Hello,", ()), ("7, world.", (UnreadRun("7", 0, 1, "backend"),))]


def test_a_text_with_digits_only_gives_no_segment_and_strict_raises():
    assert list(frontend(Orthography2IPAPhonemizer(), "en-US").segments("12.")) == []
    with pytest.raises(UnreadTextError) as error:
        frontend(Orthography2IPAPhonemizer(), "en-US", strict=True).phonemize("12.")
    assert error.value.unread == ("12",)


def test_the_runs_after_a_cut_leading_mark_shift_with_the_text():
    kab = frontend(GraphemePhonemizer(), "en-US", spoken_normalizer())
    segments = list(kab.segments('[[x1]] , «, 7 apple $5 720% '))
    assert_slices(segments)
    assert texts_of(segments) == ["$5", "720%"]


class Bounded(GraphemePhonemizer):
    """Bounded segments with their text, and the digit runs of a text as its unread runs."""

    def phonemize_segments(self, text, lang):
        yield Segment(("<bos>", *text.strip(), "<eos>"), bounded=True, text=text.strip())

    def unread(self, text, lang):
        return tuple(UnreadRun(m.group(), m.start(), m.end(), "backend") for m in re.finditer(r"\d+", text))


def test_joined_bounded_clauses_shift_the_runs_of_the_later_clause():
    reader = frontend(Bounded(), "en-US")
    (segment,) = reader.segments("Hi 1, ok 22.", Stages(chunk=Chunk.CLAUSE), join_sentences=True)
    assert segment.text == "Hi 1, ok 22."
    assert segment.unread == (UnreadRun("1", 3, 4, "backend"), UnreadRun("22", 9, 11, "backend"))
    assert_slices([segment])


WORDS = ["apple", "see", "ok", "Hello", "world", "Silav", "yuɣ", "n", "tmellalin"]
MARKS = [".", ",", ";", ":", "!", "?", "(", ")", "«", "»", '"', "—", "…", "\n\n", " [[x1]] "]


def random_text(rng):
    parts = []
    for _ in range(rng.randint(2, 14)):
        kind = rng.random()
        parts.append(rng.choice(WORDS) if kind < .45 else str(rng.randint(0, 999)) if kind < .65
                     else rng.choice(MARKS) if kind < .9 else f"{rng.randint(1, 9)},{rng.randint(1, 9)}")
    return " ".join(parts)


@pytest.mark.parametrize("name", ["graphemes", "o2i"])
def test_every_chunk_size_gives_the_same_runs_and_each_slices(name):
    import random
    rng = random.Random(549)
    reader = (frontend(GraphemePhonemizer(), "kab-DZ", spoken_normalizer()) if name == "graphemes"
              else frontend(Orthography2IPAPhonemizer(), "en-US"))
    for _ in range(150):
        text = random_text(rng)
        seen = set()
        for chunk, join in [(c, False) for c in Chunk] + [(Chunk.SENTENCE, True), (Chunk.CLAUSE, True)]:
            segments = list(reader.segments(text, Stages(chunk=chunk), join_sentences=join))
            assert_slices(segments)
            seen.add(tuple(sorted(texts_of(segments))))
        assert len(seen) == 1, (text, seen)
