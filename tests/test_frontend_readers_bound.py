"""TextFrontend keeps a bounded number of per-stages readers."""
import threading

import pytest

pytest.importorskip("orthography2ipa")

from scriptconv.frontend import _MAX_READERS, FrontendConfig, Stages, TextFrontend
from scriptconv.phonemizers.o2ipa import Orthography2IPAPhonemizer

TEXT = "I have cats."


def frontend():
    return TextFrontend(FrontendConfig("en-US"), Orthography2IPAPhonemizer(packaged_lexicons=False))


def stages(index):
    """Distinct stages with a casing that changes the text for odd indexes."""
    word = "dogs" if index % 2 else "cats"
    return Stages(casing=lambda text, word=word: text.replace("cats", word))


def test_readers_never_exceed_the_bound_and_outputs_match_a_fresh_frontend():
    tf = frontend()
    for index in range(_MAX_READERS * 2 + 1):
        expected = frontend().phonemize(TEXT, stages(index))
        assert tf.phonemize(TEXT, stages(index)) == expected
    assert len(tf._readers) == _MAX_READERS


def test_the_most_recently_used_reader_survives_an_eviction():
    tf = frontend()
    kept = stages(0)
    first = tf._reader(kept)
    for index in range(1, _MAX_READERS):
        tf._reader(stages(index))
    assert tf._reader(kept) is first
    for index in range(_MAX_READERS, _MAX_READERS * 2 - 1):
        tf._reader(stages(index))
        assert tf._reader(kept) is first
    assert len(tf._readers) == _MAX_READERS


def test_an_eviction_drops_the_oldest_reader_and_keeps_the_newest():
    tf = frontend()
    values = [stages(index) for index in range(_MAX_READERS + 1)]
    for value in values:
        tf._reader(value)
    assert list(tf._readers) == values[1:]


def test_eight_threads_get_the_outputs_of_one_thread():
    tf = frontend()
    values = [stages(index) for index in range(_MAX_READERS * 2)]
    expected = [frontend().phonemize(TEXT, value) for value in values]
    failures = []

    def work(offset):
        for call in range(200):
            index = (call * 7 + offset) % len(values)
            try:
                got = tf.phonemize(TEXT, values[index])
            except Exception as error:
                failures.append(repr(error))
                continue
            if got != expected[index]:
                failures.append((index, got))

    threads = [threading.Thread(target=work, args=(i,)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert failures == []
    assert len(tf._readers) == _MAX_READERS
