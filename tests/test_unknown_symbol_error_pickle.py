"""UnknownSymbolError crosses a pickle, a copy and a process boundary."""
import copy
import multiprocessing
import pickle
from concurrent.futures import ProcessPoolExecutor

import pytest

from scriptconv.notation import UnknownSymbolError, arpa_to_ipa

MESSAGE = "no arpa mapping for 'ZZ' at position 1"
NOTE = "read from line 7"
SOURCE = "batch.txt"


def _read_unknown_symbol():
    """Raise the error with a note and an attribute that a caller adds."""
    try:
        arpa_to_ipa("AA ZZ", errors="strict")
    except UnknownSymbolError as error:
        error.add_note(NOTE)
        error.source = SOURCE
        raise


def _error():
    with pytest.raises(UnknownSymbolError) as info:
        _read_unknown_symbol()
    return info.value


def _check(error):
    assert type(error) is UnknownSymbolError
    assert error.symbol == "ZZ"
    assert error.position == 1
    assert error.notation == "arpa"
    assert str(error) == MESSAGE
    assert error.args == (MESSAGE,)
    assert error.__notes__ == [NOTE]
    assert error.source == SOURCE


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
