"""Print the phonemizer backend table of docs/backends.md from the registry.

    python scripts/backend_table.py           # print the table
    python scripts/backend_table.py --write   # rewrite the table in docs/backends.md
    python scripts/backend_table.py --check   # exit 1 when docs/backends.md differs

The same flags also write or check the language table of docs/languages.md
and the member table of each family page, ``docs/backends-<family>.md``.
``--write`` and ``--check`` exit 1 and write nothing when a page lacks one of its
two markers. ``--check`` also prints how many backends the enum holds and how
many the family pages name, and fails unless each backend is named once.

The rows come from ``Phonemizer`` (enums.py), ``PHONEMIZER_REGISTRY`` and
``LANG_DEFAULTS`` (registry.py) and ``PHONEMIZER_SINCE`` (enums.py), in the order of the enum.
"""
import sys
from pathlib import Path

from scriptconv.phonemizers._moved import COPYLEFT, NONFREE
from scriptconv.phonemizers.enums import PHONEMIZER_SINCE, Phonemizer
from scriptconv.phonemizers.registry import LANG_DEFAULTS, PHONEMIZER_REGISTRY
from scriptconv.scripts import lang_to_script

DOC = Path(__file__).resolve().parent.parent / "docs" / "backends.md"
START = "<!-- backends:start -->"
END = "<!-- backends:end -->"
LANG_DOC = DOC.parent / "languages.md"
# leader tag -> a native word; a backend that returns no phonemes for it is "unsupported"
LEADERS = {"pt-PT": "casa", "pt-BR": "casa", "es-CO": "casa", "fr-FR": "maison",
           "it-IT": "casa", "de-DE": "Haus", "nl-NL": "huis", "da-DK": "hus",
           "kab": "azul", "hi-IN": "नमस्ते", "bn-IN": "নমস্কার", "mwr": "राम"}
SCORES = {"tugaphone": "[tugaphone scoreboard]"
          "(https://github.com/TigreGotico/tugaphone/blob/dev/docs/scoreboard.md)",
          "orthography2ipa": "[o2i scoreboard](https://github.com/TigreGotico/orthography2ipa"
          "/blob/dev/docs/evaluation/generated/scoreboard.md)"}
_ISSUE = " ([#494](https://github.com/TigreGotico/scriptconv/issues/494))"
NOTES = {"kab": _ISSUE, "mwr": _ISSUE}
# One reference page for each family of backends; each member is named on one page.
FAMILIES = {
    "backends-multilingual.md": ["unicode", "graphemes", "misaki", "espeak", "gruut", "goruut", "epitran",
                                 "byt5", "charsiu", "transphone", "phonetisaurus", "pawp", "orthography2ipa"],
    "backends-english.md": ["misaki_en", "deepphonemizer", "openphonemizer", "g2pen", "dizione", "leokani",
                            "nemo_ipa", "kolokwa"],
    "backends-europe.md": ["espeak_lt_accent", "tugaphone", "mwl_phonemizer", "barranquenho", "cotovia", "ahotts",
                           "euskaphone", "vosk", "tinyvoca_ru", "tiny_vanya"],
    "backends-east-asia.md": ["misaki_ja", "misaki_zh", "misaki_ko", "misaki_vi", "openjtalk", "openjtalk_prosody",
                              "cutlet", "pykakasi", "g2pk", "kog2p", "g2pc", "g2pm", "g2pw", "pypinyin",
                              "xpinyin", "jieba", "f5tts_char", "f5tts_pinyin", "tltk", "viphoneme"],
    "backends-middle-east-africa.md": ["g2pfa", "arbtok", "mantoq", "halabi", "iqra", "shami", "phonikud",
                                       "hebrew_ipa", "africa_g2p", "ghana_g2p", "matoub_kab"],
}
FAMILY_START = "<!-- family:start -->"
FAMILY_END = "<!-- family:end -->"
PACKAGES = {COPYLEFT: "scriptconv-copyleft", NONFREE: "scriptconv-nonfree"}


def table(values=None) -> str:
    """The rows of the members named in *values*, or of every member."""
    rows = ["| Backend | Class | Extra | Package | Since | Language default |",
            "|---|---|---|---|---|---|"]
    for member in Phonemizer:
        if values is not None and member.value not in values:
            continue
        module, cls, extra = PHONEMIZER_REGISTRY[member]
        package = next((name for prefix, name in PACKAGES.items()
                        if module.startswith(prefix)), "scriptconv")
        langs = ", ".join(f"`{lang}`" for lang, chain in LANG_DEFAULTS.items()
                          if member in chain)
        rows.append(f"| `{member.value}` | `{cls}` | `{extra or 'phonemizers'}` "
                    f"| {package} | {PHONEMIZER_SINCE[member]} | {langs} |")
    return "\n".join(rows) + "\n"


def _extra(member) -> str:
    return PHONEMIZER_REGISTRY[member][2] or "phonemizers"


def language_table() -> str:
    """Rows from the backend that ``phonemizer_for_lang`` returns in this environment."""
    from scriptconv.phonemizers.registry import phonemizer_for_lang
    by_class = {cls: member for member, (_, cls, _) in PHONEMIZER_REGISTRY.items()}
    rows = ["| Language | Default backend | Extra | Script | Measured score |",
            "|---|---|---|---|---|"]
    for lang, word in LEADERS.items():
        backend = phonemizer_for_lang(lang)
        member = by_class[type(backend).__name__]
        script = lang_to_script(lang)
        script = f"`{script}`" if script else "not in the map" + NOTES.get(lang, "")
        if backend.phonemize_string(word, lang).strip():
            rows.append(f"| `{lang}` | `{member.value}` | `{_extra(member)}` | {script} "
                        f"| {SCORES.get(member.value, 'none')} |")
        else:
            rows.append(f"| `{lang}` | unsupported: `{member.value}` returns no phonemes "
                        f"| `{_extra(member)}` | {script} | none |")
    leader_primaries = {lang.split("-")[0] for lang in LEADERS}
    for lang, chain in LANG_DEFAULTS.items():
        if lang in leader_primaries:
            continue
        script = lang_to_script(lang)
        script = f"`{script}`" if script else "not in the map"
        extras = list(dict.fromkeys(_extra(member) for member in chain))
        rows.append(f"| `{lang}` | {', '.join(f'`{m.value}`' for m in chain)} "
                    f"| {', '.join(f'`{e}`' for e in extras)} | {script} | none |")
    return "\n".join(rows) + "\n"


def check_families() -> int:
    """Print how many backends the enum and the family pages hold. Return 1 unless each backend is named once."""
    named = {}
    for name in FAMILIES:
        page = DOC.parent / name
        block = page.read_text(encoding="utf-8").partition(FAMILY_START)[2].partition(FAMILY_END)[0]
        for row in block.splitlines():
            if row.startswith("| `"):
                named.setdefault(row.split("|")[1].strip(" `"), []).append(name)
    members = [member.value for member in Phonemizer]
    missing = [value for value in members if value not in named]
    repeated = {value: pages for value, pages in named.items() if len(pages) > 1}
    unknown = [value for value in named if value not in members]
    print(f"{len(members)} backends in the enum, {sum(len(pages) for pages in named.values())} rows "
          f"on {len(FAMILIES)} family pages, {len(named)} distinct names; "
          f"missing {missing}, repeated {repeated}, unknown {unknown}")
    return int(bool(missing or repeated or unknown))


def _sync(doc, start, end, body, check) -> int:
    text = doc.read_text(encoding="utf-8")
    if text.count(start + "\n") != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        print(f"{doc} needs one {start} line and one {end} after it")
        return 1
    head, _, rest = text.partition(start + "\n")
    _, _, tail = rest.partition(end)
    updated = f"{head}{start}\n{body}{end}{tail}"
    if check:
        if updated != text:
            print(f"{doc} is out of date: run python scripts/backend_table.py --write")
            return 1
        return 0
    doc.write_text(updated, encoding="utf-8")
    return 0


def main(argv) -> int:
    if not argv:
        print(table(), end="")
        return 0
    if argv not in (["--check"], ["--write"]):
        print(__doc__)
        return 2
    check = argv == ["--check"]
    status = (_sync(DOC, START, END, table(), check)
              or _sync(LANG_DOC, "<!-- languages:start -->", "<!-- languages:end -->",
                       language_table(), check)
              or any(_sync(DOC.parent / name, FAMILY_START, FAMILY_END, table(values), check)
                     for name, values in FAMILIES.items()))
    return status or (check_families() if check else 0)

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
