"""Each name that ``scriptconv.phonemizers.base`` holds for another module is the object of that module.

Consumers import these names from ``base``, and ``isinstance`` and ``except`` must work through both paths.
"""
import ast
import importlib
from pathlib import Path

import pytest

from scriptconv.phonemizers import base

MOVED = {
    "builtin": ["GraphemePhonemizer", "UnicodeCodepointPhonemizer"],
    "engines": ["require_engine"],
    "errors": ["FrontendError", "MissingLanguageError", "ModelUnavailableError", "StageError", "UnreadTextError",
               "UnsupportedLanguageError"],
    "identity": ["PhonemizerIdentity"],
    "marks": ["CLAUSE_PUNCTUATION", "PhonemizedChunks", "RawPhonemizedChunks", "TextChunks", "clause_breaks",
              "join_sentences", "split_clauses", "_CLAUSE_BREAK", "_CLAUSE_TOKENS", "_DASHES", "_DASH_RUN",
              "_HYPHENS", "_JOINED_CLAUSE_MARK", "_JOINED_CLAUSE_MARKS", "_JOINERS", "_PARAGRAPH_BREAK",
              "_PAUSE_PUNCTUATION", "_SEPARATING_MARKS", "_TRAILING_PUNCTUATION", "_WHITESPACE",
              "_WORDLESS_START", "_WORD_BREAK_MARKS", "_WORD_OR_MARK", "_base_before", "_between_letters",
              "_chunk_splitter", "_clause_breaks_as_spaces", "_clause_mark", "_join"],
    "segments": ["Segment", "UnreadRun", "letter_runs_outside"],
}


@pytest.mark.parametrize("module,name", [(module, name) for module, names in MOVED.items() for name in names])
def test_base_gives_the_object_of_the_module(module, name):
    source = importlib.import_module(f"scriptconv.phonemizers.{module}")
    assert getattr(base, name) is getattr(source, name)


# a package with py.typed re-exports a name for a type checker only in the ``name as name`` form
EXPLICIT = {alias.name for node in ast.parse(Path(base.__file__).read_bytes()).body
            if isinstance(node, ast.ImportFrom) for alias in node.names if alias.asname == alias.name}


@pytest.mark.parametrize("name", [name for names in MOVED.values() for name in names])
def test_base_re_exports_the_name_explicitly(name):
    assert name in EXPLICIT


# the names that stay in base and that other packages import
@pytest.mark.parametrize("name", ["BasePhonemizer", "STRESS_MARK", "VERSION_STR", "_check_alphabet",
                                  "_primary_subtag"])
def test_base_gives_its_own_names(name):
    assert name in vars(base)
