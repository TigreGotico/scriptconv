import os
import subprocess
import sys
import threading
from unittest import mock

import pytest

from scriptconv import diacritics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_g2p_en_alphabet_error_survives_optimize_flag():
    code = (
        "from scriptconv.phonemizers.en import G2PEnPhonemizer\n"
        "from scriptconv.phonemizers.enums import Alphabet\n"
        "try:\n"
        "    G2PEnPhonemizer(alphabet=Alphabet.SAMPA)\n"
        "except ValueError as e:\n"
        "    print('ValueError', e)\n"
    )
    out = subprocess.run([sys.executable, "-O", "-c", code], capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": ROOT}, check=True).stdout
    assert out.startswith("ValueError G2PEnPhonemizer cannot emit 'sampa'")


@pytest.mark.parametrize("name", ["PHONIKUD", "TASHKEEL", "NAKDIMON"])
def test_cache_holds_at_most_eight(name):
    cache = getattr(diacritics, f"_{name}_CACHE")
    lock = getattr(diacritics, f"_{name}_LOCK")
    cache.clear()
    for i in range(20):
        diacritics._cached(cache, lock, i, lambda i=i: i)
    assert list(cache) == list(range(12, 20))
    cache.clear()


def test_threads_on_one_key_share_one_model():
    cache, lock = {}, threading.Lock()
    barrier = threading.Barrier(8)
    results = []

    def work():
        barrier.wait()
        results.append(diacritics._cached(cache, lock, "k", object))

    threads = [threading.Thread(target=work) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(results) == 8
    assert len({id(r) for r in results}) == 1
    assert len(cache) == 1


def test_tashkeel_loader_runs_once_per_key():
    diacritics._TASHKEEL_CACHE.clear()
    with mock.patch.object(diacritics, "_load_tashkeel", side_effect=lambda m, w: object()) as load:
        a = diacritics._tashkeel("m", False)
        b = diacritics._tashkeel("m", False)
        diacritics._tashkeel("m", True)
    assert a is b
    assert load.call_count == 2
    diacritics._TASHKEEL_CACHE.clear()
