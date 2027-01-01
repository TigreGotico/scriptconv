"""Stub backends that reach the paths of the frontend and of the base class."""
import dataclasses
import re
from typing import ClassVar

from differential.standins import sentence_tokenize
from scriptconv.phonemizers import Alphabet, Segment, UnreadRun
from scriptconv.phonemizers.base import (
    BasePhonemizer,
    GraphemePhonemizer,
    split_clauses,
)

# What the hook, table and unread stubs cannot read: Greek letters and emoji.
_UNREADABLE = re.compile("[\u0370-\u03ff\U0001f300-\U0001faff]+")


def _table(marks):
    """The symbols a stub writes for *marks*: ``%`` and ``&`` read as words, apostrophes are dropped."""
    symbols = []
    if not marks.endswith(");"):
        for char in marks:
            if char in "%&":
                symbols += [" ", char, char]
            elif not char.isspace() and char not in "'\u2019":
                symbols.append(char)
    return Segment(tuple(symbols), streams={"stress": (0,) * len(symbols)})


class CapitalStub(BasePhonemizer):
    """The text in capitals; the base class does the rest."""

    script_languages: ClassVar = {"Latn": "en"}
    clause_mark_langs = frozenset({"en-US"})

    def phonemize_string(self, text, lang):
        return text.upper()


class HookStub(BasePhonemizer):
    """Runs both frontend stages as hooks."""

    accepted_hooks = frozenset({"normalize", "diacritize"})

    def phonemize_string(self, text, lang):
        hooks = self.hooks(lang)
        for stage in ("normalize", "diacritize"):
            if stage in hooks:
                text = hooks[stage](text)
        return _UNREADABLE.sub("", text).upper()


class OwnedStub(BasePhonemizer):
    """Owns ``normalize``, cuts no sentence after a title, drops some text and has a mark table."""

    owned_stages = frozenset({"normalize"})

    def phonemize_string(self, text, lang):
        return _UNREADABLE.sub("", text).strip().upper()

    def unread(self, text, lang):
        return tuple(UnreadRun(match[0], match.start(), match.end(), "backend")
                     for match in _UNREADABLE.finditer(text))

    def continues_sentence(self, before, after, lang):
        return before.endswith(("Dr.", "apto.", "Sr."))

    def mark_symbols(self, marks):
        return _table(marks)


class WholeStub(OwnedStub):
    """Reads the whole text and reports its clauses, with a ``stress`` stream."""

    owned_stages = frozenset({"normalize", "diacritize"})
    reads_whole_text = True

    def phonemize_segments(self, text, lang):
        paragraphs = re.split(r"\n\s*\n", text)
        for number, paragraph in enumerate(paragraphs, 1):
            sentences = sentence_tokenize(paragraph)
            for index, sentence in enumerate(sentences, 1):
                clauses = split_clauses(sentence)
                for count, (clause, mark) in enumerate(clauses, 1):
                    symbols = tuple(self.phonemize_string(self.remove_punctuation(clause), lang))
                    ends = count == len(clauses)
                    yield Segment(symbols, mark, ends, {"stress": (1,) * len(symbols)},
                                  ends and index == len(sentences) and number < len(paragraphs),
                                  text=clause.strip())

    def word_break(self):
        return Segment((" ",), streams={"stress": (2,)})


def _bounded(text, mark, ends_sentence):
    symbols = ("<bos>", *text.upper(), "<eos>")
    # a clause with a degree sign lacks the stream, which join_sentences of the segments refuses
    streams = {} if "\u00b0" in text else {"language_ids": (1, *(2,) * len(text.upper()), 3)}
    return Segment(symbols, mark, ends_sentence, streams, bounded=True, text=text)


class BoundedStub(BasePhonemizer):
    """One bounded segment for each sentence it reads."""

    SUPPORTED_ALPHABETS = (Alphabet.IPA, Alphabet.UNICODE)

    def phonemize_string(self, text, lang):
        return text.upper()

    def phonemize_lazy(self, text, lang):
        for sentence in sentence_tokenize(text):
            yield list(sentence.upper())

    def phonemize_segments(self, text, lang):
        for sentence in sentence_tokenize(text):
            yield _bounded(sentence.strip(), None, True)

    def word_break(self):
        return Segment((" ",), streams={"language_ids": (9,)})


class WholeBoundedStub(BoundedStub):
    """Reads the whole text and gives one bounded segment for each clause."""

    owned_stages = frozenset({"normalize"})
    reads_whole_text = True

    def phonemize_segments(self, text, lang):
        for sentence in sentence_tokenize(text):
            clauses = split_clauses(sentence)
            for count, (clause, mark) in enumerate(clauses, 1):
                yield _bounded(clause.strip(), mark, count == len(clauses))

    def mark_symbols(self, marks):
        return _table(marks)


class TraceStub(BasePhonemizer):
    """The text in capitals with its language, and a log of every read."""

    def __init__(self):
        super().__init__()
        self.log = []

    def phonemize_string(self, text, lang):
        self.log.append([lang, text])
        return f"{lang}|{text.upper()}"


class BreakStub(CapitalStub):
    """Writes line breaks between the words of what it reads."""

    def phonemize_string(self, text, lang):
        return "\n " + "\n\n".join(text.split()) + " \n"


class NearStub(CapitalStub):
    SUPPORTED_LANGS = ("de", "pt-PT", "en-US", "es-ES", "ar")


class StressStub(CapitalStub):
    stress_mark_langs = frozenset({"ru"})
    clause_mark_langs = frozenset({"ru", "en-US"})


class SisterStub(CapitalStub):
    """A backend whose code a sister package holds."""


SisterStub.__module__ = "scriptconv_copyleft.stub"


class EngineStub(CapitalStub):
    engine_distribution = "differential-engine"


class DataStub(CapitalStub):
    revision_distributions = ("differential-data", "differential-absent")


class EngineDataStub(EngineStub):
    revision_distributions = ("differential-engine", "differential-data")


class MissingEngineStub(CapitalStub):
    engine_distribution = "differential-absent"


class SubGraphemeStub(GraphemePhonemizer):
    """A subclass of a registered backend, which identity names after its parent."""


class UnreadStub(CapitalStub):
    """Drops Greek and emoji and reports them; it owns no stage, so it reads clauses without punctuation."""

    clause_mark_langs = frozenset()

    def phonemize_string(self, text, lang):
        return _UNREADABLE.sub("", text).strip().upper()

    def unread(self, text, lang):
        return tuple(UnreadRun(match[0], match.start(), match.end(), "backend")
                     for match in _UNREADABLE.finditer(text))


class EmptyStub(CapitalStub):
    """Gives no phonemes."""

    def phonemize_string(self, text, lang):
        return ""


class OrderStub(CapitalStub):
    """Two installed data distributions, whose order the revision keeps."""

    revision_distributions = ("differential-z", "differential-a")


class ResolvingStub(CapitalStub):
    """Reads every tag as ``ru``, the one language where it reads the clause mark."""

    clause_mark_langs = frozenset({"ru"})

    @classmethod
    def get_lang(cls, target_lang):
        return "ru"


class LoggedWholeStub(WholeStub):
    """A whole-text backend with a log of the length of each read."""

    def __init__(self):
        super().__init__()
        self.log = []

    def phonemize_segments(self, text, lang):
        self.log.append(len(text))
        yield from super().phonemize_segments(text, lang)


class NoSegmentsStub(CapitalStub):
    """Reads whole text and gives no segments of its own."""

    reads_whole_text = True


class MixedStub(BoundedStub):
    """A bounded clause that ends no sentence, then a segment that is not bounded, then an empty one."""

    reads_whole_text = True
    owned_stages = frozenset({"normalize"})

    def phonemize_segments(self, text, lang):
        for clause in text.split(","):
            yield _bounded(clause.strip(), ",", clause.endswith("."))
            yield Segment(tuple(clause.upper()), None, False, text=clause)
            yield _bounded(clause.strip(), None, False)
        yield Segment(())


class FactoryStub(CapitalStub):
    """What a factory builds: it keeps the arguments it got."""

    def __init__(self, alphabet=Alphabet.IPA, model=None):
        super().__init__(alphabet)
        self.model = model


class ArbtokFactory(FactoryStub):
    pass


class EuskaphoneFactory(FactoryStub):
    pass


class MirandeseFactory(FactoryStub):
    pass


class EspeakFactory(FactoryStub):
    pass


class UnreadBoundedStub(WholeBoundedStub):
    """Bounded segments with no source text, and unread runs."""

    def phonemize_segments(self, text, lang):
        for segment in super().phonemize_segments(text, lang):
            yield dataclasses.replace(segment, text=None)

    def unread(self, text, lang):
        return tuple(UnreadRun(match[0], match.start(), match.end(), "backend")
                     for match in _UNREADABLE.finditer(text))


class TrailingStub(CapitalStub):
    """Reads whole text and ends no sentence."""

    reads_whole_text = True

    def phonemize_segments(self, text, lang):
        for word in text.split():
            yield Segment(tuple(word.upper()), None, False, text=word)


class WordBreakStub(CapitalStub):
    """A word break that is not a space."""

    def word_break(self):
        return Segment(("_",))


class SplitStub(CapitalStub):
    """Gives a blank sentence after the text."""

    def split_sentences(self, text, lang):
        return [text, " "]


class DeclaredStub(CapitalStub):
    """Declares one regional tag, for a tag that is near it and not equal."""

    clause_mark_langs = frozenset({"de-DE"})
    stress_mark_langs = frozenset({"de-DE"})


class FarDeclaredStub(CapitalStub):
    """Declares one tag for a tag at the largest distance that still matches: ``arz`` is 10 from ``ar-EG``."""

    clause_mark_langs = frozenset({"ar-EG"})


class UnderscoreStub(GraphemePhonemizer):
    """Starts its second sentence with an underscore and then a space."""

    def split_sentences(self, text, lang):
        return ["one.", "_ two"]


class PartBoundedStub(BoundedStub):
    """Bounded segments for each sentence but "one"."""

    def phonemize_segments(self, text, lang):
        for segment in super().phonemize_segments(text, lang):
            yield Segment(tuple(segment.text.upper()), text=segment.text) if segment.text == "one" else segment


class ConstantStub(CapitalStub):
    """Gives ``q`` for every text, also an empty one, and keeps the texts."""

    def __init__(self):
        super().__init__()
        self.log = []

    def phonemize_segments(self, text, lang):
        self.log.append(text)
        yield Segment(("q",))
