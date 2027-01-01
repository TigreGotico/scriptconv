"""Stand-ins for the modules that scriptconv imports on first use, and for the installed versions."""
import contextlib
import importlib.machinery
import re
import sys
import types
from importlib import metadata

from scriptconv.phonemizers import UnreadRun, base

# A closing quote or bracket that stands after a space stays with its sentence.
_SENTENCE_END = re.compile(r"(?<=[.!?\u2026\u3002\uff01\uff1f\u061f])\s+(?![\s\u00bb\u203a\u201d\u2019)\]])|\n+")
_DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]


def sentence_tokenize(text):
    # a lone bullet is in no sentence, so a sentence list need not reach the end of its text
    return [part for part in (raw.strip() for raw in _SENTENCE_END.split(text)) if part not in ("", "\u2022")]


# every call of a stand-in with each argument it got; a probe clears it and records it
CALLS = []


def _normalize(text, lang, say_as=None, params=None):
    mapped = vars(params) if params is not None else None
    CALLS.append(["normalize", text, lang, vars(say_as) if say_as is not None else None, mapped])
    if "\u00a7" in text:
        raise ValueError("no reading for the section sign")
    if say_as is not None:
        return f"{say_as.interpret_as}/{say_as.format}/{say_as.detail}/{lang}/{mapped} {text}"
    text = text.replace("Dr.", "Doctor").replace("%", " percent")
    return re.sub(r"[0-9]", lambda digit: f" {_DIGITS[int(digit[0])]} ", text).replace("  ", " ").strip()


def _normalizer_unread(text, lang, params=None):
    CALLS.append(["unread", text, lang, vars(params) if params is not None else None])
    return [UnreadRun(match[0], match.start(), match.end(), "normalizer")
            for match in re.finditer(r"[$\u20ac\u00a3\u00b0#@]+", text)]


class _Diacritizer:
    def __init__(self, model, waqf=False, allow_restoration=False):
        self.arguments = [model, waqf, allow_restoration]

    def diacritize(self, text):
        CALLS.append(["diacritize", text, *self.arguments])
        if self.arguments[0] == "empty":
            return ""
        if "\u0640" in text:
            raise ValueError("no marks for a tatweel")
        return re.sub("([\u0628\u062a\u0643\u0644\u0645])", "\\1\u064e", text)


def _module(name, **members):
    module = types.ModuleType(name)
    module.__spec__ = importlib.machinery.ModuleSpec(name, None)
    module.__dict__.update(members)
    return module


STAND_INS = {
    "quebra_frases": _module("quebra_frases", sentence_tokenize=sentence_tokenize),
    "text2tashkeel": _module("text2tashkeel", Diacritizer=_Diacritizer),
    "text2spoken": _module("text2spoken", normalize=_normalize, unread=_normalizer_unread,
                           distributions=lambda lang: ["text2spoken", f"differential-{lang}"], SayAs=types.SimpleNamespace,
                           FrozenMap=dict, NormalizationParams=types.SimpleNamespace),
}


@contextlib.contextmanager
def stand_ins():
    saved = {name: sys.modules.get(name) for name in STAND_INS}
    sys.modules.update(STAND_INS)
    try:
        yield
    finally:
        for name, module in saved.items():
            if module is None:
                del sys.modules[name]
            else:
                sys.modules[name] = module


@contextlib.contextmanager
def fixed_versions(absent=("differential-absent",)):
    """``importlib.metadata.version`` gives ``<name>``, and the names of *absent* are not installed.

    The scriptconv version of an identity reads ``<version>``.
    """
    real, real_own = metadata.version, base.VERSION_STR

    def version(name):
        if name in absent:
            raise metadata.PackageNotFoundError(name)
        return f"<{name}>"

    metadata.version, base.VERSION_STR = version, "<version>"
    try:
        yield
    finally:
        metadata.version, base.VERSION_STR = real, real_own
