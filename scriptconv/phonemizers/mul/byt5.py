"""Text to IPA with a ByT5 ONNX model."""

import json
import os
from typing import TYPE_CHECKING, Dict, List, Optional, Sequence

if TYPE_CHECKING:
    import numpy as np

from scriptconv.phonemizers.base import BasePhonemizer
from scriptconv.phonemizers.enums import Alphabet
from scriptconv.phonemizers.mul.session import ProviderSpec, make_session


class ByT5Phonemizer(BasePhonemizer):
    """Text to IPA with a ByT5 ONNX model."""
    MODEL2URL = {
        "OpenVoiceOS/g2p-mbyt5-12l-ipa-childes-espeak-onnx": "https://huggingface.co/OpenVoiceOS/g2p-mbyt5-12l-ipa-childes-espeak-onnx/resolve/main/fdemelo_g2p-mbyt5-12l-ipa-childes-espeak.onnx",
    }
    TOKENIZER_CONFIG_URL = "https://huggingface.co/OpenVoiceOS/g2p-multilingual-byt5-tiny-8l-ipa-childes-onnx/resolve/main/tokenizer_config.json"

    BYT5_LANGS =['ca-ES', 'cy-GB', 'da-DK', 'de-DE', 'en-GB', 'en-US', 'es-ES', 'et-EE', 'eu-ES', 'fa-IR', 'fr-FR',
                 'ga-IE', 'hr-HR', 'hu-HU', 'id-ID', 'is-IS', 'it-IT', 'ja-JP', 'ko-KR', 'nb-NO', 'nl-NL', 'pl-PL',
                 'pt-BR', 'pt-PT', 'qu-PE', 'ro-RO', 'sr-RS', 'sv-SE', 'tr-TR', 'yue-CN', 'zh-CN']
    SUPPORTED_LANGS = BYT5_LANGS

    def __init__(self, model: Optional[str] = None, tokenizer_config: Optional[str] = None,
                 providers: Optional[Sequence[ProviderSpec]] = None):
        """
        Args:
            model: path to a local ONNX model file. scriptconv never downloads
                one; MODEL2URL names where the published models live.
            tokenizer_config: path to a local ``tokenizer_config.json``
                (see TOKENIZER_CONFIG_URL).
            providers: ordered ONNX Runtime execution providers.

        Raises:
            ValueError: If either path is not a file.
        """
        super().__init__(Alphabet.IPA)
        if not model or not os.path.isfile(model):
            raise ValueError(
                "ByT5 phonemization needs a local ONNX model file: pass "
                "model=<path> (scriptconv never downloads — see MODEL2URL "
                "for the published model, or let your TTS stack resolve it)")
        if not tokenizer_config or not os.path.isfile(tokenizer_config):
            raise ValueError(
                "ByT5 phonemization needs a local tokenizer_config.json: "
                "pass tokenizer_config=<path> (see TOKENIZER_CONFIG_URL)")
        self.onnx_model_path = model
        self.tokenizer_config = tokenizer_config

        self.session = make_session(self.onnx_model_path, providers=providers)
        with open(self.tokenizer_config, "r") as f:
            self.tokens: Dict[str, int] = json.load(f).get("added_tokens_decoder", {})

    def _decode_phones(self, preds: List[int]) -> str:
        """The UTF-8 text of the predicted token ids, without the added tokens."""
        return bytes(token - 3 for token in preds
                     if str(token) not in self.tokens).decode("utf-8", errors="ignore")

    @classmethod
    def _encode_text(cls, text: str, lang: str) -> "np.ndarray":
        """The input ids of ``<lang>: text``, with *lang* matched to a model label."""
        import numpy as np
        encoded_bytes = f"<{cls.get_lang(lang)}>: {text}".encode("utf-8")
        # Byte b is token b + 3: ids 0, 1 and 2 are <pad>, </s> and <unk>.
        return np.array([[byte + 3 for byte in encoded_bytes]], dtype=np.int64)

    def _infer_onnx(self, text: str, lang: str) -> str:
        """The phonemes of *text* by greedy decoding; ``""`` for blank text."""
        import numpy as np
        if not text.strip():
            return ""
        output_names = [out.name for out in self.session.get_outputs()]
        input_ids = self._encode_text(text, lang)
        attention_mask = np.ones_like(input_ids, dtype=np.int64)
        # Decoding starts at <pad> (0) and stops at </s> (1) or after 512 tokens.
        decoder_input_ids = np.array([[0]], dtype=np.int64)
        generated_ids: List[int] = []
        for _ in range(512):
            logits = self.session.run(output_names, {"input_ids": input_ids,
                                                     "attention_mask": attention_mask,
                                                     "decoder_input_ids": decoder_input_ids})[0]
            next_token_id = np.argmax(logits[0, -1, :]).item()
            generated_ids.append(next_token_id)
            if next_token_id == 1:
                break
            decoder_input_ids = np.concatenate(
                (decoder_input_ids, np.array([[next_token_id]], dtype=np.int64)), axis=1)
        return self._decode_phones(generated_ids)

    def phonemize_string(self, text: str, lang: str) -> str:
        return self._infer_onnx(text, lang)
