import json
import os
import tempfile
from unittest import mock

import pytest

from scriptconv.phonemizers.mul import ByT5Phonemizer, CharsiuPhonemizer


@pytest.mark.parametrize("cls", [ByT5Phonemizer, CharsiuPhonemizer])
def test_use_cuda_is_removed(cls):
    with tempfile.TemporaryDirectory() as tmp:
        model = os.path.join(tmp, "m.onnx")
        tok = os.path.join(tmp, "t.json")
        open(model, "wb").close()
        with open(tok, "w") as f:
            json.dump({}, f)
        with mock.patch("scriptconv.phonemizers.mul.byt5.make_session"):
            with pytest.raises(TypeError, match="use_cuda"):
                cls(model=model, tokenizer_config=tok, use_cuda=True)
