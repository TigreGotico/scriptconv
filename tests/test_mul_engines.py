"""What the ``mul`` backends give to their engines, with stand-in engines."""
import sys
from unittest.mock import MagicMock, patch

import pytest

from scriptconv.phonemizers.mul import (
    CharsiuPhonemizer,
    EpitranPhonemizer,
    make_session,
)


@pytest.mark.parametrize("given, used", [
    (None, ["CPUExecutionProvider"]),
    (("CUDAExecutionProvider", "CPUExecutionProvider"), ["CUDAExecutionProvider", "CPUExecutionProvider"]),
])
def test_make_session_runs_on_the_cpu_unless_the_caller_names_providers(given, used):
    onnxruntime = MagicMock()
    with patch.dict(sys.modules, {"onnxruntime": onnxruntime}):
        make_session("model.onnx", providers=given)
    onnxruntime.InferenceSession.assert_called_once_with("model.onnx", providers=used)


def test_charsiu_reads_one_word_at_a_time_and_joins_with_spaces():
    phonemizer = CharsiuPhonemizer.__new__(CharsiuPhonemizer)
    phonemizer._infer_onnx = lambda word, lang: f"[{word}]"
    assert phonemizer.phonemize_string("one  two\nthree.", "eng-uk") == "[one] [two] [three.]"


def test_epitran_gets_the_text_unchanged():
    epitran = MagicMock()
    epitran.Epitran.return_value.transliterate.side_effect = lambda text: f"<{text}>"
    with patch.dict(sys.modules, {"epitran": epitran}):
        phonemizer = EpitranPhonemizer()
    assert phonemizer.phonemize_string(".Hola, mundo.", "spa-Latn") == "<.Hola, mundo.>"
