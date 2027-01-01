"""The mark ranges of diacritics.py and conventions.py differ on the code points of DIFFERENCES.

``strip_diacritics`` removes one set of marks for Arabic and one for Hebrew. The conventions
``tashkeel`` and ``niqqud`` are the ones with the same role, and ``kashida``, ``quranic-marks``
and ``teamim`` have no counterpart in diacritics.py. A change to one of these tables fails here.
"""
import unicodedata

from scriptconv.conventions import CONVENTION_REGISTRY
from scriptconv.diacritics import _ARABIC_MARKS, _HEBREW_MARKS

# code point, Unicode name, the tables that hold it
DIFFERENCES = (
    (0x0591, "HEBREW ACCENT ETNAHTA", "teamim"),
    (0x0592, "HEBREW ACCENT SEGOL", "teamim"),
    (0x0593, "HEBREW ACCENT SHALSHELET", "teamim"),
    (0x0594, "HEBREW ACCENT ZAQEF QATAN", "teamim"),
    (0x0595, "HEBREW ACCENT ZAQEF GADOL", "teamim"),
    (0x0596, "HEBREW ACCENT TIPEHA", "teamim"),
    (0x0597, "HEBREW ACCENT REVIA", "teamim"),
    (0x0598, "HEBREW ACCENT ZARQA", "teamim"),
    (0x0599, "HEBREW ACCENT PASHTA", "teamim"),
    (0x059A, "HEBREW ACCENT YETIV", "teamim"),
    (0x059B, "HEBREW ACCENT TEVIR", "teamim"),
    (0x059C, "HEBREW ACCENT GERESH", "teamim"),
    (0x059D, "HEBREW ACCENT GERESH MUQDAM", "teamim"),
    (0x059E, "HEBREW ACCENT GERSHAYIM", "teamim"),
    (0x059F, "HEBREW ACCENT QARNEY PARA", "teamim"),
    (0x05A0, "HEBREW ACCENT TELISHA GEDOLA", "teamim"),
    (0x05A1, "HEBREW ACCENT PAZER", "teamim"),
    (0x05A2, "HEBREW ACCENT ATNAH HAFUKH", "teamim"),
    (0x05A3, "HEBREW ACCENT MUNAH", "teamim"),
    (0x05A4, "HEBREW ACCENT MAHAPAKH", "teamim"),
    (0x05A5, "HEBREW ACCENT MERKHA", "teamim"),
    (0x05A6, "HEBREW ACCENT MERKHA KEFULA", "teamim"),
    (0x05A7, "HEBREW ACCENT DARGA", "teamim"),
    (0x05A8, "HEBREW ACCENT QADMA", "teamim"),
    (0x05A9, "HEBREW ACCENT TELISHA QETANA", "teamim"),
    (0x05AA, "HEBREW ACCENT YERAH BEN YOMO", "teamim"),
    (0x05AB, "HEBREW ACCENT OLE", "teamim"),
    (0x05AC, "HEBREW ACCENT ILUY", "teamim"),
    (0x05AD, "HEBREW ACCENT DEHI", "teamim"),
    (0x05AE, "HEBREW ACCENT ZINOR", "teamim"),
    (0x05AF, "HEBREW MARK MASORA CIRCLE", "teamim"),
    (0x05C0, "HEBREW PUNCTUATION PASEQ", "teamim"),
    (0x05C4, "HEBREW MARK UPPER DOT", "strip_diacritics he, teamim"),
    (0x05C5, "HEBREW MARK LOWER DOT", "strip_diacritics he, teamim"),
    (0x0640, "ARABIC TATWEEL", "kashida"),
    (0x0653, "ARABIC MADDAH ABOVE", "strip_diacritics ar"),
    (0x0654, "ARABIC HAMZA ABOVE", "strip_diacritics ar"),
    (0x0655, "ARABIC HAMZA BELOW", "strip_diacritics ar"),
    (0x06D6, "ARABIC SMALL HIGH LIGATURE SAD WITH LAM WITH ALEF MAKSURA", "quranic-marks"),
    (0x06D7, "ARABIC SMALL HIGH LIGATURE QAF WITH LAM WITH ALEF MAKSURA", "quranic-marks"),
    (0x06D8, "ARABIC SMALL HIGH MEEM INITIAL FORM", "quranic-marks"),
    (0x06D9, "ARABIC SMALL HIGH LAM ALEF", "quranic-marks"),
    (0x06DA, "ARABIC SMALL HIGH JEEM", "quranic-marks"),
    (0x06DB, "ARABIC SMALL HIGH THREE DOTS", "quranic-marks"),
    (0x06DC, "ARABIC SMALL HIGH SEEN", "quranic-marks"),
    (0x06DF, "ARABIC SMALL HIGH ROUNDED ZERO", "quranic-marks"),
    (0x06E0, "ARABIC SMALL HIGH UPRIGHT RECTANGULAR ZERO", "quranic-marks"),
    (0x06E1, "ARABIC SMALL HIGH DOTLESS HEAD OF KHAH", "quranic-marks"),
    (0x06E2, "ARABIC SMALL HIGH MEEM ISOLATED FORM", "quranic-marks"),
    (0x06E3, "ARABIC SMALL LOW SEEN", "quranic-marks"),
    (0x06E4, "ARABIC SMALL HIGH MADDA", "quranic-marks"),
    (0x06E7, "ARABIC SMALL HIGH YEH", "quranic-marks"),
    (0x06E8, "ARABIC SMALL HIGH NOON", "quranic-marks"),
    (0x06E9, "ARABIC PLACE OF SAJDAH", "quranic-marks"),
    (0x06EA, "ARABIC EMPTY CENTRE LOW STOP", "quranic-marks"),
    (0x06EB, "ARABIC EMPTY CENTRE HIGH STOP", "quranic-marks"),
    (0x06EC, "ARABIC ROUNDED HIGH STOP WITH FILLED CENTRE", "quranic-marks"),
    (0x06ED, "ARABIC SMALL LOW MEEM", "quranic-marks"),
    (0x08F0, "ARABIC OPEN FATHATAN", "tashkeel"),
    (0x08F1, "ARABIC OPEN DAMMATAN", "tashkeel"),
    (0x08F2, "ARABIC OPEN KASRATAN", "tashkeel"),
)


def _convention(name):
    return {cp for lo, hi in CONVENTION_REGISTRY[name].ranges for cp in range(lo, hi + 1)}


def test_the_mark_ranges_differ_on_the_listed_code_points():
    tables = {"strip_diacritics ar": _ARABIC_MARKS, "strip_diacritics he": _HEBREW_MARKS}
    tables.update({name: _convention(name) for name in ("tashkeel", "kashida", "quranic-marks", "niqqud", "teamim")})
    differing = ((_ARABIC_MARKS ^ tables["tashkeel"]) | (_HEBREW_MARKS ^ tables["niqqud"])
                 | tables["kashida"] | tables["quranic-marks"] | tables["teamim"])
    found = tuple((cp, unicodedata.name(chr(cp)), ", ".join(name for name, marks in tables.items() if cp in marks))
                  for cp in sorted(differing))
    assert found == DIFFERENCES
