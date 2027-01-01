"""UnknownSymbolError crosses a pickle, a copy and a process boundary."""
import copy
import multiprocessing
import pickle
from concurrent.futures import ProcessPoolExecutor

import pytest

from scriptconv.notation import UnknownSymbolError, arpa_to_ipa

MESSAGE = "no arpa mapping for 'ZZ' at position 0"


def _read_unknown_symbol():
    return arpa_to_ipa("ZZ", errors="strict")


def _error():
    with pytest.raises(UnknownSymbolError) as info:
        _read_unknown_symbol()
    return info.value


def _check(error):
    assert type(error) is UnknownSymbolError
    assert error.symbol == "ZZ"
    assert error.position == 0
    assert error.notation == "arpa"
    assert str(error) == MESSAGE
    assert error.args == (MESSAGE,)


@pytest.mark.parametrize("protocol", range(2, pickle.HIGHEST_PROTOCOL + 1))
def test_pickle_round_trip(protocol):
    _check(pickle.loads(pickle.dumps(_error(), protocol)))


@pytest.mark.parametrize("duplicate", [copy.copy, copy.deepcopy])
def test_copy(duplicate):
    _check(duplicate(_error()))


def test_worker_process_delivers_the_error():
    context = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(1, mp_context=context) as pool:
        future = pool.submit(_read_unknown_symbol)
        with pytest.raises(UnknownSymbolError) as info:
            future.result(timeout=60)
    _check(info.value)
