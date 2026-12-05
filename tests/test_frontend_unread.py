"""The runs of each chunk that reach the listener as nothing or as raw characters."""
import sys
import threading

import pytest

pytest.importorskip("text2spoken")
pytest.importorskip("orthography2ipa")
pytest.importorskip("quebra_frases")

import text2spoken

from scriptconv.frontend import Chunk, FrontendConfig, Stages, TextFrontend, spoken_normalizer
from scriptconv.phonemizers import GraphemePhonemizer, UnreadRun, UnreadTextError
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
