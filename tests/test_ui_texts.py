"""Every text of the page exists in Russian, Kazakh and English.

app.js keeps the texts in one object T = {ru: {...}, kk: {...}, en: {...}}. A key missing in one
language shows up on the page as the Russian text or as the bare key, which is easy to miss by eye.
"""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "guide" / "static"
JS = (STATIC / "app.js").read_text(encoding="utf-8")
HTML = (STATIC / "index.html").read_text(encoding="utf-8")
PLURAL_FORMS = {"one", "few", "many", "other"}  # Intl.PluralRules forms differ by language


def _block(lang: str) -> str:
    start = JS.index(f"\n  {lang}: {{")
    end = JS.index("\n  },", start)
    return JS[start:end]


def keys(lang: str) -> set[str]:
    code = re.sub(r'"(?:[^"\\]|\\.)*"', '""', _block(lang))  # drop the texts: "the city: ..." is no key
    found = set(re.findall(r"(?:^|[{,\s])([a-zA-Z_]\w*):\s", code))
    return found - PLURAL_FORMS - {lang}


def test_all_languages_have_the_same_texts():
    ru, kk, en = keys("ru"), keys("kk"), keys("en")
    assert len(ru) > 100
    assert ru - kk == set(), f"missing in Kazakh: {sorted(ru - kk)}"
    assert ru - en == set(), f"missing in English: {sorted(ru - en)}"
    assert (kk | en) - ru == set(), f"missing in Russian: {sorted((kk | en) - ru)}"


def test_every_text_the_page_asks_for_exists():
    ru = keys("ru")
    used = set(re.findall(r'data-i18n="(\w+)"', HTML))
    used |= set(re.findall(r'\bt\("(\w+)"\)', JS))
    assert used - ru == set(), f"texts used but not defined: {sorted(used - ru)}"


def test_shared_plans_cannot_inject_html():
    """A share link carries a whole plan that anyone can write by hand (XSS).

    Map tooltips are HTML in Leaflet, so plan texts there must be escaped; render() must clean
    numbers, coordinates and links first; a source link must be http(s), never javascript:.
    """
    for call in re.findall(r"\.bind(?:Tooltip|Popup)\((`[^`]*`)", JS):
        assert re.search(r"\$\{(?!esc\(|i \+ 1\}|t\()", call) is None, f"unescaped text in {call}"
    body = JS[JS.index("function render(data"):]
    assert body.index("cleanPlan(data)") < body.index("innerHTML")
    assert "s.source_url = safeUrl(s.source_url)" in JS
    assert "^https?:" in JS[JS.index("const safeUrl"):][:80]
