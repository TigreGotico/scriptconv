"""Phonemizers that read many languages, one module for each engine.

The engine modules read their own globals: patch a name in the module that reads it.
"""

import json as json
import os as os
import shutil as shutil
import subprocess as subprocess
import threading as threading
import weakref as weakref
from typing import (Dict as Dict, List as List, Optional as Optional,
                    Sequence as Sequence, Tuple as Tuple, TYPE_CHECKING as TYPE_CHECKING)

from linguatag import (LanguageTag as LanguageTag,
                       LanguageTagError as LanguageTagError,
                       parse_tag as parse_tag,
                       standardize_lang as standardize_lang)

from scriptconv.diacritics import _diacritizer_family as _diacritizer_family, strip_diacritics as strip_diacritics
from scriptconv.phonemizers.base import (BasePhonemizer as BasePhonemizer,
                                         UnsupportedLanguageError as UnsupportedLanguageError,
                                         require_engine as require_engine)
from scriptconv.phonemizers.enums import Alphabet as Alphabet
from scriptconv.phonemizers.mul.cantonese import _is_hk_cantonese as _is_hk_cantonese
from scriptconv.phonemizers.mul.session import ProviderSpec as ProviderSpec, make_session as make_session
from scriptconv.phonemizers.mul.byt5 import ByT5Phonemizer as ByT5Phonemizer
from scriptconv.phonemizers.mul.charsiu import CharsiuPhonemizer as CharsiuPhonemizer
from scriptconv.phonemizers.mul.epitran import EpitranPhonemizer as EpitranPhonemizer
from scriptconv.phonemizers.mul.goruut import (GoruutPhonemizer as GoruutPhonemizer,
                                               _stop_goruut_server as _stop_goruut_server)
from scriptconv.phonemizers.mul.gruut import (GruutPhonemizer as GruutPhonemizer,
                                              _CopyingLookup as _CopyingLookup,
                                              _GRUUT as _GRUUT,
                                              _GruutProcessors as _GruutProcessors)
from scriptconv.phonemizers.mul.phonetisaurus import PhonetisaurusPhonemizer as PhonetisaurusPhonemizer
