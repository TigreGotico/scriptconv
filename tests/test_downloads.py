"""scriptconv.downloads: sha256-checked, atomic model downloads. The network is mocked."""
import hashlib
import urllib.error
from io import BytesIO

import pytest

from scriptconv import downloads
from scriptconv.downloads import ModelDownloadError, cache_dir, fetch
from scriptconv.phonemizers.base import ModelUnavailableError

PAYLOAD = b"model bytes" * 1000
SHA = hashlib.sha256(PAYLOAD).hexdigest()


@pytest.fixture
def opener(tmp_path, monkeypatch):
    monkeypatch.setenv("SCRIPTCONV_CACHE", str(tmp_path))
    calls = []
    body = {"data": PAYLOAD}

    def urlopen(url):
        calls.append(url)
        return BytesIO(body["data"])

    monkeypatch.setattr(downloads.urllib.request, "urlopen", urlopen)
    return calls, body


def test_good_download_lands_in_cache_and_is_not_repeated(tmp_path, opener):
    calls, _ = opener
    path = fetch("http://x/m.bin", SHA, "sub/m.bin")
    assert path == tmp_path / "scriptconv" / "sub" / "m.bin"
    assert path.read_bytes() == PAYLOAD
    assert fetch("http://x/m.bin", SHA, "sub/m.bin") == path
    assert calls == ["http://x/m.bin"]


@pytest.mark.parametrize("data", [PAYLOAD[:-1], b"other"])
def test_truncated_or_wrong_hash_raises_and_leaves_no_file(tmp_path, opener, data):
    opener[1]["data"] = data
    with pytest.raises(ModelDownloadError, match="sha256"):
        fetch("http://x/m.bin", SHA, "sub/m.bin")
    assert list((tmp_path / "scriptconv" / "sub").iterdir()) == []


def test_network_error_raises_typed_error_and_leaves_no_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SCRIPTCONV_CACHE", str(tmp_path))

    def offline(url):
        raise urllib.error.URLError("unreachable")

    monkeypatch.setattr(downloads.urllib.request, "urlopen", offline)
    with pytest.raises(ModelUnavailableError, match="unreachable"):
        fetch("http://x/m.bin", SHA, "m.bin")
    assert list((tmp_path / "scriptconv").iterdir()) == []


def test_cache_dir_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SCRIPTCONV_CACHE", str(tmp_path / "a"))
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "b"))
    assert cache_dir() == tmp_path / "a" / "scriptconv"
    monkeypatch.delenv("SCRIPTCONV_CACHE")
    assert cache_dir() == tmp_path / "b" / "scriptconv"


def test_deep_phonemizer_download_goes_to_the_scriptconv_cache(tmp_path, opener):
    from scriptconv.phonemizers.en import DeepPhonemizer
    url = DeepPhonemizer._BASE_URL + "latin_ipa_forward.pt"
    path = fetch(url, None, "deepphonemizer/latin_ipa_forward.pt")
    assert path == tmp_path / "scriptconv" / "deepphonemizer" / "latin_ipa_forward.pt"
