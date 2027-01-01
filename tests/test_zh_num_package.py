"""The Chinese number rules are in the package ``scriptconv.phonemizers.zh_num``, and the old path gives each name."""
import hashlib
import importlib
import pickle
import tomllib
from fnmatch import fnmatch
from importlib.resources import files
from pathlib import Path

import pytest

import scriptconv.phonemizers.zh as zh
import scriptconv.phonemizers.zh_num as package
from tests.test_size_guard import MODULE_SIZES
from tests.test_wheel_licences import UNITS

# The names that the copied module defines. Imported names are not pinned.
NAMES = [
    "COM_QUANTIFIERS", "DIGITS", "RE_DECIMAL_NUM", "RE_DEFAULT_NUM", "RE_FRAC", "RE_INTEGER", "RE_NUMBER",
    "RE_PERCENTAGE", "RE_POSITIVE_QUANTIFIERS", "RE_RANGE", "UNITS", "_get_value", "num2str",
    "replace_default_num", "replace_frac", "replace_negative_num", "replace_number", "replace_percentage",
    "replace_positive_quantifier", "replace_range", "verbalize_cardinal", "verbalize_digit",
]
CLASSES = ["BaseChinesePinyinPhonemizer", "G2pCPhonemizer", "G2pMPhonemizer", "JiebaPhonemizer",
           "PypinyinPhonemizer", "XpinyinPhonemizer"]
OLD = "scriptconv.phonemizers._thirdparty.zh_num"
NEW = "scriptconv.phonemizers.zh_num.num"
ROOT = Path(__file__).resolve().parents[1]


def test_the_old_path_gives_the_objects_of_the_copied_file():
    module, copied = importlib.import_module(OLD), importlib.import_module(NEW)
    assert sorted(name for name in vars(module) if not name.startswith("__")) == sorted(NAMES)
    assert [name for name in NAMES if getattr(module, name) is not getattr(copied, name)] == []


def test_the_package_gives_no_name_of_its_own():
    assert [name for name in vars(package) if not name.startswith("__")] == ["num"]


def test_the_zh_backends_read_numbers_with_the_copied_file():
    assert zh.num2str is importlib.import_module(NEW).num2str


@pytest.mark.parametrize("name", CLASSES)
def test_each_class_keeps_its_path(name):
    cls = getattr(zh, name)
    assert cls.__module__ == "scriptconv.phonemizers.zh"
    assert pickle.dumps(cls, protocol=0) == f"cscriptconv.phonemizers.zh\n{name}\np0\n.".encode()


# AGENTS.md: the copied files are not edited
@pytest.mark.parametrize("name, sha256", [
    ("num.py", "484480ea0bd2256dcb67414ba326d79f64a96f1aa14138bd4e0fd4d886792586"),
    ("LICENSE", "c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4"),
])
def test_the_copied_files_are_not_edited(name, sha256):
    data = (Path(package.__file__).parent / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == sha256


def test_the_size_guard_measures_the_init_and_not_the_copied_file():
    assert "scriptconv/phonemizers/zh_num/__init__.py" in MODULE_SIZES
    assert "scriptconv/phonemizers/zh_num/num.py" not in MODULE_SIZES


def test_the_licence_is_the_one_that_notice_names():
    unit = next(u for u in UNITS if u["Unit"] == ["PaddlePaddle Chinese number rules"])
    assert unit["Licence"] == ["Apache-2.0, scriptconv/phonemizers/zh_num/LICENSE"]
    assert "Apache License" in (ROOT / "scriptconv/phonemizers/zh_num/LICENSE").read_text(encoding="utf-8")


def test_upstream_md_is_package_data():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = project["tool"]["setuptools"]["package-data"].get("scriptconv.phonemizers.zh_num", [])
    assert any(fnmatch("UPSTREAM.md", pattern) for pattern in patterns)
    assert (files("scriptconv.phonemizers.zh_num") / "UPSTREAM.md").is_file()
