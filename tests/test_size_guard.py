"""Module size and function size stay within limits.

The sources are read as text and as ``ast``: no project module is imported.
The copied engines are upstream code, so the limits do not apply to them.
"""
import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MAX_MODULE_LINES = 800
MAX_FUNCTION_LINES = 80
COPIED_ENGINES = ("scriptconv/phonemizers/_thirdparty/", "scriptconv/phonemizers/_vendored/")

# The value is the largest size that the module or function may have.
# An entry leaves a list when it is within the limit.
LONG_MODULES = {
    "scriptconv/notation.py": 1649,  # task S40 removes it
    "scriptconv/frontend.py": 1473,  # tasks S30 to S34 remove it
    "scriptconv/phonemizers/base.py": 1053,  # task S20 removes it
}

LONG_FUNCTIONS = {}  # key: "path::function" or "path::Class.method"


def _function_lines(node):
    """Lines from the ``def`` line to the last line, without the docstring; decorators do not count."""
    lines = node.end_lineno - node.lineno + 1
    if ast.get_docstring(node) is not None:
        lines -= node.body[0].end_lineno - node.body[0].lineno + 1
    return lines


def _functions(node, prefix=""):
    """``(name, lines)`` of each function and method; a nested function is part of its parent."""
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield prefix + child.name, _function_lines(child)
        elif isinstance(child, ast.ClassDef):
            yield from _functions(child, f"{prefix}{child.name}.")
        else:
            yield from _functions(child, prefix)


MODULE_SIZES = {}
FUNCTION_SIZES = {}
for _file in sorted((ROOT / "scriptconv").rglob("*.py")):
    _path = _file.relative_to(ROOT).as_posix()
    if _path.startswith(COPIED_ENGINES):
        continue
    _source = _file.read_bytes()
    # bytes split at line ends only; str also splits at U+2028 and form feed
    MODULE_SIZES[_path] = len(_source.splitlines())
    for _name, _lines in _functions(ast.parse(_source, filename=str(_file))):
        _key = f"{_path}::{_name}"
        # a property and its setter share a name: the longer one counts
        FUNCTION_SIZES[_key] = max(_lines, FUNCTION_SIZES.get(_key, 0))


def _stale(sizes, limit, allowed):
    return [f"{key}: {sizes.get(key, 'does not exist')}, remove it from the list"
            for key in allowed if sizes.get(key, 0) <= limit]


@pytest.mark.parametrize("path", MODULE_SIZES)
def test_module_size(path):
    lines, limit = MODULE_SIZES[path], LONG_MODULES.get(path, MAX_MODULE_LINES)
    assert lines <= limit, f"{path}: {lines} lines, the limit is {limit}: split the module"


@pytest.mark.parametrize("path", MODULE_SIZES)
def test_function_size(path):
    long = [f"{key}: {lines} lines, the limit is {LONG_FUNCTIONS.get(key, MAX_FUNCTION_LINES)}"
            for key, lines in FUNCTION_SIZES.items()
            if key.startswith(f"{path}::") and lines > LONG_FUNCTIONS.get(key, MAX_FUNCTION_LINES)]
    assert not long, f"split the function: {long}"


def test_long_modules_only_shrinks():
    stale = _stale(MODULE_SIZES, MAX_MODULE_LINES, LONG_MODULES)
    assert not stale, f"LONG_MODULES: {stale}"


def test_long_functions_only_shrinks():
    stale = _stale(FUNCTION_SIZES, MAX_FUNCTION_LINES, LONG_FUNCTIONS)
    assert not stale, f"LONG_FUNCTIONS: {stale}"
