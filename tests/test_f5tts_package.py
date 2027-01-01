"""``scriptconv.phonemizers.f5tts`` is a package, and each name of the module stays importable."""
import hashlib
import importlib
import pickle
import re
import tomllib
from fnmatch import fnmatch
from importlib.resources import files
from pathlib import Path

import pytest

import scriptconv.phonemizers.f5tts as package
from tests.test_size_guard import MODULE_SIZES

# The names that the module scriptconv.phonemizers.f5tts defined. Imported names are not pinned.
NAMES = ["F5TTSCharPhonemizer", "F5TTSPinyinPhonemizer", "__all__"]
OLD = "scriptconv.phonemizers._thirdparty.f5tts"
NEW = "scriptconv.phonemizers.f5tts.pinyin_tokens"
ROOT = Path(__file__).resolve().parents[1]


def test_the_package_gives_each_name_of_the_module():
    assert [name for name in NAMES if name not in dir(package)] == []
    assert package.__all__ == ["F5TTSCharPhonemizer", "F5TTSPinyinPhonemizer"]


@pytest.mark.parametrize("name", package.__all__)
def test_each_class_keeps_its_path(name):
    cls = getattr(package, name)
    assert cls.__module__ == "scriptconv.phonemizers.f5tts"
    assert pickle.dumps(cls, protocol=0) == f"cscriptconv.phonemizers.f5tts\n{name}\np0\n.".encode()


# AGENTS.md: the copied files are not edited
@pytest.mark.parametrize("name, sha256", [
    ("pinyin_tokens.py", "20f4d734f2732ec8b2a01ae0bdfe1d11f9d7426e1ec991859241a09d4d9b96ab"),
    ("LICENSE", "2e5906377b773827f48fcfc54c7057c6058de3a1697c8c6f672a7535358d5025"),
])
def test_the_copied_files_are_not_edited(name, sha256):
    data = (Path(package.__file__).parent / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256


def test_the_old_path_gives_the_same_objects():
    old, new = importlib.import_module(OLD), importlib.import_module(NEW)
    for name in ("_CUSTOM_TRANS", "convert_char_to_pinyin", "is_chinese"):
        assert getattr(old, name) is getattr(new, name), name


def test_the_size_guard_measures_the_wrapper_and_not_the_copied_file():
    assert "scriptconv/phonemizers/f5tts/__init__.py" in MODULE_SIZES
    assert "scriptconv/phonemizers/f5tts/pinyin_tokens.py" not in MODULE_SIZES


def test_upstream_and_notice_name_the_same_commit():
    notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
    block = next(b for b in notice.split("\n\n") if b.startswith("Unit: F5-TTS "))
    upstream = (ROOT / "scriptconv/phonemizers/f5tts/UPSTREAM.md").read_text(encoding="utf-8")
    assert re.findall(r"^- Commit: `([0-9a-f]{40})`$", upstream, re.M) == re.findall(r"commit ([0-9a-f]+)", block)


def test_upstream_md_is_package_data():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = project["tool"]["setuptools"]["package-data"].get("scriptconv.phonemizers.f5tts", [])
    assert any(fnmatch("UPSTREAM.md", pattern) for pattern in patterns)
    assert (files("scriptconv.phonemizers.f5tts") / "UPSTREAM.md").is_file()
