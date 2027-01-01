"""Phonemizers that read many languages, one module for each engine.

The engine modules read their own globals: patch a name in the module that reads it.
"""

from scriptconv.phonemizers.mul.byt5 import ByT5Phonemizer as ByT5Phonemizer
from scriptconv.phonemizers.mul.cantonese import _is_hk_cantonese as _is_hk_cantonese
from scriptconv.phonemizers.mul.charsiu import CharsiuPhonemizer as CharsiuPhonemizer
from scriptconv.phonemizers.mul.epitran import EpitranPhonemizer as EpitranPhonemizer
from scriptconv.phonemizers.mul.goruut import GoruutPhonemizer as GoruutPhonemizer
from scriptconv.phonemizers.mul.goruut import _stop_goruut_server as _stop_goruut_server
from scriptconv.phonemizers.mul.gruut import _GRUUT as _GRUUT
from scriptconv.phonemizers.mul.gruut import GruutPhonemizer as GruutPhonemizer
from scriptconv.phonemizers.mul.gruut import _CopyingLookup as _CopyingLookup
from scriptconv.phonemizers.mul.gruut import _GruutProcessors as _GruutProcessors
from scriptconv.phonemizers.mul.phonetisaurus import (
    PhonetisaurusPhonemizer as PhonetisaurusPhonemizer,
)
from scriptconv.phonemizers.mul.session import ProviderSpec as ProviderSpec
from scriptconv.phonemizers.mul.session import make_session as make_session
