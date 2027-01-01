"""The built wheel holds only files under Apache-2.0 or MIT.

The wrappers under a copyleft or a non-commercial licence are in the
scriptconv-copyleft and scriptconv-nonfree packages. This test builds the
wheel from a copy of the source tree and reads every file in it.
"""
import gzip
import re
import shutil
import subprocess
import sys
import zipfile
from email.parser import Parser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXPRESSION = "Apache-2.0 AND MIT AND LicenseRef-CMUdict"
# LicenseRef-CMUdict is the CMUdict licence: BSD-2-Clause with one added
# sentence and an acknowledgement, so no SPDX identifier matches it.
PERMISSIVE = {"Apache-2.0", "MIT", "LicenseRef-CMUdict"}
# Text that each licence notice holds.
NOTICE_TEXT = {"MIT": ("MIT License",),
               "Apache-2.0": ("Apache-2.0", "Apache License, Version 2.0",
                              "Apache License 2.0"),
               "LicenseRef-CMUdict": ("Carnegie Mellon University",
                                      "Redistribution and use in source and binary forms")}

# Every file in these directories is first-party or third-party code, and a
# third-party file must be under a Path of NOTICE.
VENDORED = ("scriptconv/data/", "scriptconv/phonemizers/_thirdparty/",
            "scriptconv/phonemizers/_vendored/")
FIRST_PARTY = {
    "scriptconv/data/__init__.py",
    "scriptconv/phonemizers/_thirdparty/__init__.py",
    "scriptconv/phonemizers/_vendored/__init__.py",
}
FIELDS = ("Unit", "Upstream", "Licence", "Path", "Notice-file", "Note")
LICENCE_FILES = ("LICENSE", "COPYING", "NOTICE")


def _notice_units():
    """The blocks of NOTICE that start with ``Unit:``, as ``{field: [values]}``."""
    units = []
    for block in re.split(r"\n\s*\n", (ROOT / "NOTICE").read_text(encoding="utf-8")):
        if not block.startswith("Unit:"):
            continue
        unit = {field: [] for field in FIELDS}
        for line in block.splitlines():
            if line.startswith("  "):
                unit[field][-1] += " " + line.strip()
                continue
            field, value = line.split(": ", 1)
            unit[field].append(value.strip())
        assert all(unit[field] for field in ("Unit", "Upstream", "Licence", "Path")), block
        units.append(unit)
    return units


def _licence(value):
    """``"MIT, path"`` as ``("MIT", "path")``; ``no notice file`` gives ``None``."""
    licence, notice = value.split(", ", 1)
    return licence, None if notice == "no notice file" else notice


UNITS = _notice_units()
# path -> (licences, the notice the wheel carries for each licence)
THIRD_PARTY = {path: tuple(map(_licence, unit["Licence"]))
               for unit in UNITS for path in unit["Path"]}
NOTICES = ({notice for licences in THIRD_PARTY.values() for _, notice in licences if notice}
           | {notice for unit in UNITS for notice in unit["Notice-file"]})

# The text of a restricted licence, in any file.
RESTRICTED_TEXT = re.compile(
    r"GNU (Lesser |Affero |Library )?General Public License|Attribution-NonCommercial"
    r"|creativecommons\.org/licenses/by-nc", re.IGNORECASE)
# A restricted licence named in a licence file.
RESTRICTED_NAME = re.compile(r"\b[AL]?GPL\b|\bGPL-|CC[- ]BY-NC|non-?commercial", re.IGNORECASE)


@pytest.fixture(scope="module")
def wheel(tmp_path_factory):
    source = tmp_path_factory.mktemp("source")
    for name in ("pyproject.toml", "README.md", "LICENSE", "NOTICE"):
        shutil.copy(ROOT / name, source / name)
    shutil.copytree(ROOT / "scriptconv", source / "scriptconv",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    out = tmp_path_factory.mktemp("wheel")
    build = subprocess.run(
        [sys.executable, "-c",
         "import sys; from setuptools import build_meta; print(build_meta.build_wheel(sys.argv[1]))",
         str(out)], cwd=source, capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    return zipfile.ZipFile(out / build.stdout.strip().splitlines()[-1])


def _dist_info(wheel):
    return next(n.split("/")[0] for n in wheel.namelist() if n.endswith(".dist-info/METADATA"))


def _text(wheel, name):
    data = wheel.read(name)
    if name.endswith(".gz"):
        data = gzip.decompress(data)
    return data.decode("utf-8", "ignore")


def _path_of(name):
    """The longest Path of NOTICE that holds *name*, or ``None``."""
    return max((path for path in THIRD_PARTY
                if name == path or path.endswith("/") and name.startswith(path)),
               key=len, default=None)


def _third_party(name):
    return THIRD_PARTY.get(_path_of(name))


def _vendored(wheel):
    """The third-party files of the wheel, without the notices."""
    return [n for n in wheel.namelist()
            if n.startswith(VENDORED) and n not in FIRST_PARTY and n not in NOTICES]


def test_each_unit_and_path_of_notice_is_there_once():
    names = [name for unit in UNITS for name in unit["Unit"]]
    paths = [path for unit in UNITS for path in unit["Path"]]
    assert len(names) == len(set(names)) == len(UNITS)
    assert len(paths) == len(set(paths))


def test_each_path_of_notice_exists():
    missing = [path for path in [*THIRD_PARTY, *NOTICES]
               if not (ROOT / path).is_dir() if not (ROOT / path).is_file()]
    assert missing == []
    assert [path for path in THIRD_PARTY if path.endswith("/") != (ROOT / path).is_dir()] == []


def test_the_metadata_declares_the_licence_expression(wheel):
    metadata = Parser().parsestr(wheel.read(f"{_dist_info(wheel)}/METADATA").decode())
    assert metadata["License-Expression"] == EXPRESSION
    assert not [c for c in metadata.get_all("Classifier") or [] if c.startswith("License ::")]


def test_every_vendored_file_declares_a_permissive_licence(wheel):
    vendored = _vendored(wheel)
    assert vendored
    assert [n for n in vendored if _third_party(n) is None] == []
    assert {licence for n in vendored for licence, _ in _third_party(n)} <= PERMISSIVE


def test_the_wheel_carries_each_third_party_notice(wheel):
    licences = f"{_dist_info(wheel)}/licenses/"
    assert _text(wheel, licences + "NOTICE")
    for notice in NOTICES:
        assert _text(wheel, licences + notice)
    for licence, notice in (pair for licences in THIRD_PARTY.values() for pair in licences):
        if notice is not None:
            text = _text(wheel, licences + notice)
            assert any(name in text for name in NOTICE_TEXT[licence]), notice


def test_a_licence_without_a_notice_file_is_named_in_each_file(wheel):
    wrong = [(name, licence) for name in _vendored(wheel)
             for licence, notice in _third_party(name) or ()
             if notice is None and not any(t in _text(wheel, name) for t in NOTICE_TEXT[licence])]
    assert wrong == []


def test_notice_names_each_licence_file(wheel):
    files = [n for n in wheel.namelist()
             if n.startswith(VENDORED) and n.rsplit("/", 1)[-1].startswith(LICENCE_FILES)]
    assert files
    assert [n for n in files if n not in NOTICES] == []


def test_a_folder_with_its_own_licence_has_its_own_path(wheel):
    """A Path does not reach from outside into a folder that holds a licence file."""
    folders = {notice.rsplit("/", 1)[0] + "/" for notice in NOTICES}
    wrong = []
    for name in _vendored(wheel):
        nearest = max((f for f in folders if name.startswith(f)), key=len, default="")
        path = _path_of(name)
        if path is not None and len(path) < len(nearest):
            wrong.append((name, path))
    assert wrong == []


def test_no_file_holds_a_restricted_licence(wheel):
    found = {}
    for name in wheel.namelist():
        text = _text(wheel, name)
        basename = name.rsplit("/", 1)[-1]
        is_licence = "/licenses/" in name or basename.startswith(("LICENSE", "COPYING", "NOTICE"))
        match = RESTRICTED_TEXT.search(text) or (is_licence and RESTRICTED_NAME.search(text))
        if match:
            found[name] = match.group(0)
    assert found == {}
