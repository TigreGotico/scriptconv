"""The language tags that the Cantonese resources answer."""

from linguatag import LanguageTagError, parse_tag, standardize_lang


def _is_hk_cantonese(lang: str) -> bool:
    """True for Cantonese in a Han script, or Chinese in Hong Kong or Macau in Traditional script.

    The Cantonese resources of Charsiu, Goruut and Transphone carry no region
    and are written in Traditional script, so these tags resolve to them
    directly, not by language distance. A tag that names another script
    (`yue-Latn`, `zh-Hans-HK`) gets no Cantonese resource from this rule.
    """
    try:
        tag = parse_tag(standardize_lang(lang))
    except LanguageTagError:
        return False
    if tag.language == "yue":
        return tag.script in (None, "Hani", "Hans", "Hant")
    return tag.language == "zh" and tag.region in ("HK", "MO") and tag.script in (None, "Hani", "Hant")
