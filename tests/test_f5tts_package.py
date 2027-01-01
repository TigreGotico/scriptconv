"""``scriptconv.phonemizers.f5tts`` is a package, and each name of the module stays importable."""
import importlib

import scriptconv.phonemizers.f5tts as package
from tests.test_size_guard import MODULE_SIZES

# dir() of the module scriptconv.phonemizers.f5tts before it became a package.
NAMES = ['Alphabet', 'BasePhonemizer', 'F5TTSCharPhonemizer', 'F5TTSPinyinPhonemizer', 'Iterator', 'List',
         'Segment', '__all__', '__builtins__', '__cached__', '__doc__', '__file__', '__loader__', '__name__',
         '__package__', '__spec__']
OLD = "scriptconv.phonemizers._thirdparty.f5tts"
NEW = "scriptconv.phonemizers.f5tts.pinyin_tokens"


def test_the_package_gives_each_name_of_the_module():
    assert [name for name in NAMES if name not in dir(package)] == []
    assert package.__all__ == ["F5TTSCharPhonemizer", "F5TTSPinyinPhonemizer"]


def test_the_old_path_gives_the_same_objects():
    old, new = importlib.import_module(OLD), importlib.import_module(NEW)
    for name in ("_CUSTOM_TRANS", "List", "convert_char_to_pinyin", "is_chinese"):
        assert getattr(old, name) is getattr(new, name), name


def test_the_size_guard_measures_the_wrapper_and_not_the_copied_file():
    assert "scriptconv/phonemizers/f5tts/wrapper.py" in MODULE_SIZES
    assert "scriptconv/phonemizers/f5tts/pinyin_tokens.py" not in MODULE_SIZES
