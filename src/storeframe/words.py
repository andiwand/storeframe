"""Words the stores turn down in pictures and their text.

Both stores refuse "best", "#1", "free" and prices on store pictures, and Play
asks the feature graphic not to say them. A free app that says "free" also
promises what may need a purchase. The list is OpenDocument.ios's event copy
check, which covers its eleven store languages and Android's extra ones.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from .design import Design

REFUSED = (
    "best", "#1", "free", "price",
    "beste", "kostenlos", "gratis", "gratuit", "gratuito", "grátis", "darmowy", "darmowe",
    "бесплатно", "бесплатный", "ücretsiz", "mejor", "meilleur", "migliore", "najlepszy", "melhor",
    "лучший", "en iyi", "bäst", "zdarma", "nejlepší", "tasuta", "parim",
    "मुफ़्त", "मुफ्त", "सबसे अच्छा", "無料", "最高", "免费", "最好",
)

# Currency signs and amounts.
PRICE = re.compile(r"[$€£¥₹₽₺]|\b\d+[.,]\d{2}\b")

_CJK = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")


def refused(text: str) -> list[str]:
    """What in ``text`` a store would turn down."""
    lowered = text.lower()
    found = []
    for word in REFUSED:
        # CJK has no spaces between words, so there a word is found anywhere
        pattern = re.escape(word) if _CJK.search(word) else rf"(?<!\w){re.escape(word)}(?!\w)"
        if re.search(pattern, lowered):
            found.append(word)
    if PRICE.search(text):
        found.append("a price")
    return found


def texts(design: Design) -> Iterator[tuple[str, str]]:
    """Every text the design puts in a picture, as (where, text)."""
    def each(where: str, by_locale) -> Iterator[tuple[str, str]]:
        if isinstance(by_locale, str):
            yield where, by_locale
        elif isinstance(by_locale, dict):
            for locale, value in by_locale.items():
                for line in [value] if isinstance(value, str) else value:
                    yield f"{where} {locale}", line

    for screen in design.screens:
        yield from each(f"screen {screen.name}", screen.headline)
    yield from each("brand name", design.brand.get("name"))
    yield from each("brand line", design.brand.get("line"))
    yield from each("banner line", design.banner.get("line"))
    for beat in design.video.get("beats", []):
        yield from each(f"video beat {beat.get('name')}", beat.get("caption"))
    end = design.video.get("end", {})
    yield from each("video end line", end.get("line"))


def check(design: Design) -> list[str]:
    """One problem per text that says something a store would turn down.

    The end card's ``pro_line`` is left out: it says what needs a purchase,
    which is what the stores ask for."""
    return [f"{where}: says {', '.join(repr(word) for word in found)} in {text!r}"
            for where, text in texts(design) if (found := refused(text))]
