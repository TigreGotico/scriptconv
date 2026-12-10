"""Pure-python tests for scriptconv.diacritics strip/overlay helpers.

No optional backend is required — strip_diacritics/_overlay_marks
never load a phonemizer model.
"""
import hashlib
import os

import pytest

from scriptconv.phonemizers.base import ModelUnavailableError

from scriptconv.diacritics import (
    strip_diacritics,
    _overlay_marks,
    _STRESS_MARKS,
    _ARABIC_MARKS,
    _HEBREW_MARKS,
    STRESS_LANGS,
)


def test_strip_removes_combining_acute_preserves_cyrillic():
    assert strip_diacritics("мой родно́й край", "ru") == "мой родной край"


def test_strip_preserves_precomposed_cyrillic_letters():
    # й (U+0439) and ё (U+0451) are precomposed, not combining marks — they
    # must survive stripping even alongside a combining acute.
    text = "ёж, война́, май"  # combining acute (U+0301) after "а" in "война́"
    stripped = strip_diacritics(text, "ru")
    assert "ё" in stripped
    assert "й" in stripped
    assert stripped == "ёж, война, май"


def test_strip_arabic_removes_tashkeel_preserves_consonants():
    assert strip_diacritics("مُحَمَّد", "ar") == "محمد"


def test_strip_arabic_preserves_hamza_carrier():
    stripped = strip_diacritics("أَحْمَد", "ar")
    assert stripped.startswith("أ")


def test_strip_hebrew_removes_niqqud_preserves_consonants():
    # שָׁלוֹם with niqqud -> bare consonants שלום
    stripped = strip_diacritics("שָׁלוֹם", "he")
    assert stripped == "שלום"


def test_strip_bare_az_uses_broad_stress_lang_membership():
    # Bare "az"/"uz" are script-ambiguous for *generation* (stressonnx needs
    # az-Cyrl/az-Latn to actually run), but stripping is a pure codepoint
    # filter that needs no model — it must still work for the bare tag
    # rather than raising the native-orthography ValueError.
    text = "za" + "\u0301" + "mok"  # combining acute (U+0301), not precomposed á
    assert strip_diacritics(text, "az") == "zamok"


@pytest.mark.parametrize("text,lang", [
    ("café", "pt"),
    ("café", "en"),
    ("café", "es"),
    ("café", "arg"),
    ("café", "her"),
    ("café", "arn"),
])
def test_strip_raises_for_native_orthography_langs(text, lang):
    with pytest.raises(ValueError):
        strip_diacritics(text, lang)


@pytest.mark.parametrize("lang", [
    "ru", "uk", "be", "ar", "ar-SA", "he", "he-IL", "bg", "ka",
])
def test_overlay_marks_exist(lang):
    assert _overlay_marks(lang) is not None


@pytest.mark.parametrize("lang", [
    "pt", "pt-PT", "en", "arg", "her", "arn",
])
def test_overlay_marks_absent(lang):
    assert _overlay_marks(lang) is None


def test_overlay_marks_stress_lang():
    # "az"/"uz" are script-ambiguous bare tags (stressonnx only serves the
    # az-Cyrl/az-Latn/uz-Cyrl/uz-Latn variants) — pick an unambiguous member.
    lang = next(t for t in STRESS_LANGS if t not in ("az", "uz"))
    assert _overlay_marks(lang) == _STRESS_MARKS


def test_overlay_marks_arabic():
    assert _overlay_marks("ar") == _ARABIC_MARKS


def test_overlay_marks_hebrew():
    assert _overlay_marks("he") == _HEBREW_MARKS


def test_overlay_marks_none_for_native_orthography():
    assert _overlay_marks("pt") is None
    assert _overlay_marks("en") is None


class TestHebrewDiacritizerAutoProvisions:
    def test_no_model_given_auto_provisions(self, monkeypatch):
        from scriptconv import diacritics, downloads

        monkeypatch.setitem(diacritics._PHONIKUD_CACHE, "/sentinel/path.onnx", object())
        monkeypatch.setattr(diacritics, "_default_phonikud_model",
                             lambda: "/sentinel/path.onnx")
        result = diacritics._phonikud(None)
        assert result is diacritics._PHONIKUD_CACHE["/sentinel/path.onnx"]

    def test_explicit_path_bypasses_provisioner(self, monkeypatch):
        from scriptconv import diacritics, downloads

        calls = []
        monkeypatch.setattr(diacritics, "_default_phonikud_model",
                             lambda: calls.append(1) or "/should/not/be/used.onnx")

        class FakePhonikud:
            def __init__(self, model):
                self.model = model

        monkeypatch.setattr(diacritics, "_PHONIKUD_CACHE", {})
        import sys
        import types
        fake_mod = types.ModuleType("phonikud_onnx")
        fake_mod.Phonikud = FakePhonikud
        monkeypatch.setitem(sys.modules, "phonikud_onnx", fake_mod)

        result = diacritics._phonikud("/explicit/path.onnx")
        assert result.model == "/explicit/path.onnx"
        assert calls == []  # provisioner never invoked


class TestPhonikudModelResolver:
    def test_callable_resolver_invoked_lazily(self, monkeypatch):
        from scriptconv import diacritics, downloads

        calls = []

        def resolver():
            calls.append(1)
            return "/from/callable.onnx"

        class FakePhonikud:
            def __init__(self, model):
                self.model = model

        monkeypatch.setattr(diacritics, "_PHONIKUD_CACHE", {})
        import sys
        import types
        fake_mod = types.ModuleType("phonikud_onnx")
        fake_mod.Phonikud = FakePhonikud
        monkeypatch.setitem(sys.modules, "phonikud_onnx", fake_mod)

        assert calls == []  # not resolved at construction
        result = diacritics._phonikud(resolver)
        assert calls == [1]
        assert result.model == "/from/callable.onnx"


class TestDefaultPhonikudModelProvisioning:
    def test_downloads_to_cache_dir_and_returns_path(self, monkeypatch, tmp_path):
        from scriptconv import diacritics, downloads

        monkeypatch.setenv("SCRIPTCONV_CACHE", str(tmp_path))
        calls = []

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                if calls and calls[-1] == "read-done":
                    return b""
                calls.append("read-done")
                return b"dummy-onnx-bytes"

        def fake_urlopen(url):
            calls.append(("urlopen", url))
            return FakeResponse()

        monkeypatch.setattr(downloads.urllib.request, "urlopen", fake_urlopen)
        monkeypatch.setattr(diacritics, "_PHONIKUD_SHA256", hashlib.sha256(b"dummy-onnx-bytes").hexdigest())

        path = diacritics._default_phonikud_model()
        assert path == str(tmp_path / "scriptconv" / "phonikud" / "phonikud-1.0.int8.onnx")
        assert os.path.isfile(path)

        # idempotent: second call must not re-download
        urlopen_calls_before = sum(1 for c in calls if isinstance(c, tuple))
        diacritics._default_phonikud_model()
        urlopen_calls_after = sum(1 for c in calls if isinstance(c, tuple))
        assert urlopen_calls_before == urlopen_calls_after == 1

    def test_multi_chunk_download_writes_every_byte(self, monkeypatch, tmp_path):
        from scriptconv import diacritics, downloads

        first = b"a" * (1024 * 1024)
        second = b"last byte"
        payload = first + second
        monkeypatch.setenv("SCRIPTCONV_CACHE", str(tmp_path))

        class FakeResponse:
            def __init__(self):
                self.parts = iter([first, second])

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return next(self.parts, b"")

        monkeypatch.setattr(downloads.urllib.request, "urlopen", lambda url: FakeResponse())
        monkeypatch.setattr(diacritics, "_PHONIKUD_SHA256", hashlib.sha256(payload).hexdigest())
        path = diacritics._default_phonikud_model()
        with open(path, "rb") as f:
            assert f.read() == payload

    def test_failed_download_leaves_no_partial_file(self, monkeypatch, tmp_path):
        from scriptconv import diacritics, downloads

        monkeypatch.setenv("SCRIPTCONV_CACHE", str(tmp_path))

        def failing_urlopen(url):
            raise OSError("network unavailable")

        monkeypatch.setattr(downloads.urllib.request, "urlopen", failing_urlopen)

        with pytest.raises(ModelUnavailableError):
            diacritics._default_phonikud_model()

        dest = tmp_path / "scriptconv" / "phonikud" / "phonikud-1.0.int8.onnx"
        assert not dest.exists()
        cache_dir = tmp_path / "scriptconv" / "phonikud"
        if cache_dir.exists():
            assert list(cache_dir.iterdir()) == []


class TestEuropeanPortugueseSenseDiacritics:
    """Real bifonia — it is on PyPI, so this exercises the actual backend."""

    def test_thirst_sense_gets_closed_vowel(self):
        from scriptconv.diacritics import diacritize
        out = diacritize("Tenho muita sede hoje.", "pt")
        assert out == "Tenho muita sêde hoje."

    def test_seat_sense_gets_open_vowel(self):
        from scriptconv.diacritics import diacritize
        out = diacritize("A sede da empresa fica em Lisboa.", "pt")
        assert out == "A séde da empresa fica em Lisboa."

    def test_no_homograph_unchanged(self):
        from scriptconv.diacritics import diacritize
        text = "O cão correu no jardim."
        assert diacritize(text, "pt") == text

    def test_brazilian_portuguese_excluded(self):
        from scriptconv.diacritics import diacritize
        text = "Tenho muita sede hoje."
        assert diacritize(text, "pt-BR") == text


PORTUGUESE_ROUTING_TAGS = [
    "pt", "pt-PT", "pt_PT", "PT-pt", "pt-PT-x-porto", "pt-PT-x-lisbon",
    "pt-Latn-PT", "por", "pt-BR", "pt-AO", "pt-MZ", "gl", "es", "und", "",
]


class TestEuropeanPortugueseRoutingFollowsLinguatag:
    """European Portuguese is every tag linguatag puts at distance 0 from
    ``pt-PT``, and bifonia receives the caller's tag with a ``pt`` primary subtag."""

    def test_routing_matches_linguatag_distance(self):
        from linguatag import lang_distance
        from scriptconv.diacritics import _diacritizer_family, _is_european_portuguese
        expected = {tag: lang_distance(tag, "pt-PT") == 0
                    for tag in PORTUGUESE_ROUTING_TAGS}
        assert {tag: _is_european_portuguese(tag)
                for tag in PORTUGUESE_ROUTING_TAGS} == expected
        assert {tag: _diacritizer_family(tag) for tag in PORTUGUESE_ROUTING_TAGS} == {
            tag: "pt" if is_european else None for tag, is_european in expected.items()}

    def test_lect_tags_get_bifonia_marks(self):
        from bifonia import add_extra_diacritics
        from scriptconv.diacritics import diacritize
        text = "Ele soma os números."
        for tag in ("pt-PT-x-porto", "pt-PT-x-lisbon", "pt-Latn-PT"):
            marked = add_extra_diacritics(text, tag)
            assert marked != text
            assert diacritize(text, tag) == marked
        # bifonia refuses the ISO 639-3 code, so it gets the same tag under "pt"
        for tag, bifonia_tag in (("por", "pt"), ("por-PT", "pt-PT"),
                                 ("por-PT-x-porto", "pt-PT-x-porto")):
            marked = add_extra_diacritics(text, bifonia_tag)
            assert marked != text
            assert diacritize(text, tag) == marked

    def test_bifonia_receives_the_full_tag(self, monkeypatch):
        import bifonia
        from scriptconv.diacritics import diacritize
        received = []

        def record(sentence, lang=None):
            received.append(lang)
            return sentence

        monkeypatch.setattr(bifonia, "add_extra_diacritics", record)
        for tag in ("pt-PT", "pt-PT-x-porto", "pt_PT"):
            diacritize("Tenho muita sede hoje.", tag)
        assert received == ["pt-PT", "pt-PT-x-porto", "pt_PT"]

    def test_bifonia_receives_por_as_pt(self, monkeypatch):
        import bifonia
        from scriptconv.diacritics import diacritize
        received = []

        def record(sentence, lang=None):
            received.append(lang)
            return sentence

        monkeypatch.setattr(bifonia, "add_extra_diacritics", record)
        for tag in ("por", "por-PT", "por-PT-x-porto", "POR_PT-x-porto"):
            diacritize("Tenho muita sede hoje.", tag)
        assert received == ["pt", "pt-PT", "pt-PT-x-porto", "pt_PT-x-porto"]

    def test_non_portuguese_tags_need_no_linguatag(self, monkeypatch):
        import sys
        from scriptconv.diacritics import diacritize
        monkeypatch.setitem(sys.modules, "linguatag", None)
        text = "hello"
        assert diacritize(text, "en") == text
        with pytest.raises(ValueError):
            strip_diacritics("café", "en")
        with pytest.raises(ImportError, match=r"scriptconv\[phonemizers\]"):
            diacritize("Tenho muita sede hoje.", "pt-PT-x-porto")


class TestEastSlavicStressRouting:
    """stressonnx is not yet on PyPI — routing is verified against a stub."""

    def _stub(self, calls):
        import types
        mod = types.ModuleType("stressonnx")

        def stress(text, lang, model=None):
            calls.append((text, lang, model))
            return "STRESSED"

        mod.stress = stress
        return mod

    def test_russian_routes_to_stress_backend(self):
        import sys
        from unittest import mock
        from scriptconv.diacritics import diacritize
        calls = []
        with mock.patch.dict(sys.modules, {"stressonnx": self._stub(calls)}):
            out = diacritize("замок стоит", "ru", model="silero")
        assert out == "STRESSED"
        assert calls == [("замок стоит", "ru", "silero")]

    def test_ukrainian_and_belarusian_route_too(self):
        import sys
        from unittest import mock
        from scriptconv.diacritics import diacritize
        for lang in ("uk", "be"):
            calls = []
            with mock.patch.dict(sys.modules, {"stressonnx": self._stub(calls)}):
                diacritize("текст", lang, model="ruaccent")
            assert calls == [("текст", lang, "ruaccent")], lang

    def test_additional_stressonnx_languages_route_too(self):
        import sys
        from unittest import mock
        from scriptconv.diacritics import diacritize
        for lang in ("kk", "hy", "az-Latn"):
            calls = []
            with mock.patch.dict(sys.modules, {"stressonnx": self._stub(calls)}):
                diacritize("text", lang, model="simple")
            assert calls == [("text", lang, "simple")], lang

    def test_berber_does_not_false_match_belarusian(self):
        import sys
        from unittest import mock
        from scriptconv.diacritics import diacritize
        calls = []
        with mock.patch.dict(sys.modules, {"stressonnx": self._stub(calls)}):
            out = diacritize("azul", "ber")
        assert out == "azul"
        assert calls == []

    def test_missing_stressonnx_raises_named_importerror(self):
        import sys
        from unittest import mock
        from scriptconv.diacritics import diacritize
        with mock.patch.dict(sys.modules, {"stressonnx": None}):
            with pytest.raises(ImportError) as ctx:
                diacritize("замок", "ru")
        assert "stressonnx" in str(ctx.value)


class TestFamilyAgreesWithStressonnxResolution:
    """``_diacritizer_family`` must never claim a lang stressonnx rejects,
    and must never reject a lang stressonnx actually resolves — the two
    have to agree by construction (real installed stressonnx 0.0.3a2, no
    model inference: ``_stress`` itself is monkeypatched)."""

    def test_regional_tag_routes_to_stress_and_calls_through_with_raw_tag(self, monkeypatch):
        from scriptconv import diacritics, downloads
        calls = []
        monkeypatch.setattr(diacritics, "_stress",
                             lambda text, lang, model=None: calls.append((text, lang)) or "STRESSED")
        out = diacritics.diacritize("замок", "ru-RU")
        assert out == "STRESSED"
        assert calls == [("замок", "ru-RU")]

    def test_bare_az_does_not_route_to_stress(self, monkeypatch):
        from scriptconv import diacritics, downloads
        monkeypatch.setattr(diacritics, "_stress",
                             lambda text, lang, model=None: (_ for _ in ()).throw(
                                 AssertionError("stress backend must not be called for bare 'az'")))
        # bare "az" is script-ambiguous for stressonnx (only az-Cyrl/az-Latn
        # exist) — no UnsupportedLanguageError should escape scriptconv, and
        # the stress backend must never be invoked for it.
        out = diacritics.diacritize("salam", "az")
        assert out == "salam"

    def test_bare_uz_does_not_route_to_stress(self, monkeypatch):
        from scriptconv import diacritics, downloads
        monkeypatch.setattr(diacritics, "_stress",
                             lambda text, lang, model=None: (_ for _ in ()).throw(
                                 AssertionError("stress backend must not be called for bare 'uz'")))
        out = diacritics.diacritize("salom", "uz")
        assert out == "salom"

    def test_script_qualified_az_routes_to_stress(self, monkeypatch):
        from scriptconv import diacritics, downloads
        calls = []
        monkeypatch.setattr(diacritics, "_stress",
                             lambda text, lang, model=None: calls.append((text, lang)) or "STRESSED")
        out = diacritics.diacritize("salam", "az-Latn")
        assert out == "STRESSED"
        assert calls == [("salam", "az-Latn")]

    def test_ru_latn_does_not_crash_and_is_not_claimed_by_stress(self, monkeypatch):
        from scriptconv import diacritics, downloads
        monkeypatch.setattr(diacritics, "_stress",
                             lambda text, lang, model=None: (_ for _ in ()).throw(
                                 AssertionError("stress backend must not be called for 'ru-Latn'")))
        # "ru-Latn" names a script Russian isn't written in — stressonnx
        # raises UnsupportedLanguageError for it, so the family test must
        # not claim it either; scriptconv falls through to unchanged text.
        text = "zamok"
        assert diacritics.diacritize(text, "ru-Latn") == text

    def test_fallback_matches_real_stressonnx_on_every_probe(self):
        # ``pip install scriptconv[stress]`` must change only whether
        # generation *works*, never which tags are claimed as stress-family
        # — so the no-extra-installed fallback and the real, installed
        # stressonnx must agree on every probe tag.
        from scriptconv.diacritics import _is_stress_lang, _is_stress_lang_fallback

        probes = ["ru", "ru-RU", "ru-Latn", "az", "uz", "az-Latn", "az-Cyrl",
                  "uz-Latn", "uz-Cyrl", "uk", "be", "be_BY", "ka", "hy", "ber", "en"]
        for tag in probes:
            assert _is_stress_lang_fallback(tag) == _is_stress_lang(tag), tag

    def test_fallback_reads_underscore_as_a_tag_separator(self):
        from scriptconv.diacritics import _is_stress_lang_fallback
        assert _is_stress_lang_fallback("be_BY") is True


class TestStressFamilyRoutingWithoutStressonnxInstalled:
    """``_is_stress_lang`` must apply the same script-ambiguity rule whether
    or not stressonnx is importable, so routing never depends on the
    optional extra being installed."""

    def _hide_stressonnx(self, monkeypatch):
        import sys
        monkeypatch.setitem(sys.modules, "stressonnx", None)
        monkeypatch.setitem(sys.modules, "stressonnx.langs", None)
        monkeypatch.setitem(sys.modules, "stressonnx.errors", None)

    def test_bare_az_not_claimed_without_extra(self, monkeypatch):
        from scriptconv import diacritics, downloads
        self._hide_stressonnx(monkeypatch)
        assert diacritics._is_stress_lang("az") is False
        assert diacritics.diacritize("salam", "az") == "salam"

    def test_bare_uz_not_claimed_without_extra(self, monkeypatch):
        from scriptconv import diacritics, downloads
        self._hide_stressonnx(monkeypatch)
        assert diacritics._is_stress_lang("uz") is False

    def test_script_qualified_az_claimed_without_extra(self, monkeypatch):
        from scriptconv import diacritics, downloads
        self._hide_stressonnx(monkeypatch)
        assert diacritics._is_stress_lang("az-Latn") is True

    def test_ru_latn_not_claimed_without_extra(self, monkeypatch):
        from scriptconv import diacritics, downloads
        self._hide_stressonnx(monkeypatch)
        assert diacritics._is_stress_lang("ru-Latn") is False

    def test_regional_ru_claimed_without_extra(self, monkeypatch):
        from scriptconv import diacritics, downloads
        self._hide_stressonnx(monkeypatch)
        assert diacritics._is_stress_lang("ru-RU") is True
