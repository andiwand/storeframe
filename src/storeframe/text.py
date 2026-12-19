"""Headline fonts and fitting.

The bundled font is Nunito (SIL Open Font License), a variable font covering
Latin and Cyrillic. Scripts it cannot set - Devanagari, Greek, Hangul and the
Chinese and Japanese ones - are looked up on the system instead of bundled,
since a CJK font is 10-16 MB per language.
"""

from __future__ import annotations

import functools
import re
from collections.abc import Sequence
from importlib import resources
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .layout import Layout

BUNDLED_FONT = "Nunito[wght].ttf"

# A candidate is (regular, bold, marker). The marker picks a face out of a .ttc
# collection by its family and style names, since face order in the Noto CJK
# collections is not fixed; a pair of markers picks one face per weight from a
# collection that holds both.
NOTO = "/usr/share/fonts/truetype/noto/NotoSans%s.ttf"
NOTO_CJK = "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc"
# The last resort on macOS: Hiragino and PingFang are downloadable rather than
# installed, while this one has been in /Library/Fonts forever. One weight only.
ARIAL_UNICODE = "/Library/Fonts/Arial Unicode.ttf"

Marker = str | tuple[str, str] | None

SCRIPTS: dict[str, tuple[str, list[tuple[str, str, Marker]]]] = {
    "devanagari": (
        "fonts-noto-core on Debian/Ubuntu, or Devanagari Sangam MN on macOS",
        [
            ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
             "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", None),
            ("/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
             "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc", ("Regular", "Bold")),
            ("/System/Library/Fonts/Kohinoor.ttc", "/System/Library/Fonts/Kohinoor.ttc", ("Regular", "Bold")),
        ],
    ),
    "japanese": (
        "fonts-noto-cjk on Debian/Ubuntu, or Hiragino Sans on macOS",
        [
            (NOTO_CJK % "Regular", NOTO_CJK % "Bold", "JP"),
            ("/System/Library/Fonts/Hiragino Sans W4.ttc",
             "/System/Library/Fonts/Hiragino Sans W7.ttc", None),
            (ARIAL_UNICODE, ARIAL_UNICODE, None),
        ],
    ),
    "chinese": (
        "fonts-noto-cjk on Debian/Ubuntu, or PingFang on macOS",
        [
            (NOTO_CJK % "Regular", NOTO_CJK % "Bold", "SC"),
            ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/PingFang.ttc", "SC"),
            ("/System/Library/Fonts/Hiragino Sans GB.ttc",
             "/System/Library/Fonts/Hiragino Sans GB.ttc", None),
            (ARIAL_UNICODE, ARIAL_UNICODE, None),
        ],
    ),
    # Taiwan and Hong Kong write other letterforms than the mainland: a Simplified
    # face sets the same characters, but they read as foreign there.
    "chinese-traditional": (
        "fonts-noto-cjk on Debian/Ubuntu, or PingFang or Heiti on macOS",
        [
            (NOTO_CJK % "Regular", NOTO_CJK % "Bold", "TC"),
            ("/System/Library/Fonts/PingFang.ttc", "/System/Library/Fonts/PingFang.ttc", "TC"),
            ("/System/Library/Fonts/STHeiti Light.ttc",
             "/System/Library/Fonts/STHeiti Medium.ttc", "TC"),
        ],
    ),
    "korean": (
        "fonts-noto-cjk on Debian/Ubuntu, or Apple SD Gothic Neo on macOS",
        [
            (NOTO_CJK % "Regular", NOTO_CJK % "Bold", "KR"),
            ("/System/Library/Fonts/AppleSDGothicNeo.ttc",
             "/System/Library/Fonts/AppleSDGothicNeo.ttc", ("NeoRegular", "NeoBold")),
        ],
    ),
    # SF Rounded is the nearest thing to Nunito that has Greek.
    "greek": (
        "fonts-noto-core on Debian/Ubuntu; macOS has SF Rounded",
        [
            (NOTO % "-Regular", NOTO % "-Bold", None),
            ("/System/Library/Fonts/SFNSRounded.ttf", "/System/Library/Fonts/SFNSRounded.ttf", None),
            ("/System/Library/Fonts/Supplemental/Arial.ttf",
             "/System/Library/Fonts/Supplemental/Arial Bold.ttf", None),
        ],
    ),
}

# Language subtag -> script that needs a system font.
WRITTEN_IN = {
    "el": "greek",
    "hi": "devanagari",
    "ja": "japanese",
    "ko": "korean",
    "zh": "chinese",
}

# Chinese written in Traditional letters: by script, or by the regions that use them.
TRADITIONAL = {"hant", "tw", "hk", "mo"}

# Scripts whose system font has no Latin letters; those are set in the design font.
WITHOUT_LATIN = {"devanagari"}
LATIN = re.compile(r"([!-~]*[A-Za-z0-9][!-~]*)")

BOLD = ("bold", "black", "extrabold")


class MissingFont(RuntimeError):
    pass


def bundled_font() -> Path:
    return Path(str(resources.files("storeframe") / "fonts" / BUNDLED_FONT))


def script_of(locale: str | None) -> str | None:
    if not locale:
        return None
    language, *rest = locale.replace("_", "-").lower().split("-")
    script = WRITTEN_IN.get(language)
    if script == "chinese" and TRADITIONAL.intersection(rest):
        return "chinese-traditional"
    return script


def _face_in(path: str, size: int, marker: str | None) -> ImageFont.FreeTypeFont:
    if marker is None:
        return ImageFont.truetype(path, size)
    for index in range(20):
        try:
            found = ImageFont.truetype(path, size, index=index)
        except (OSError, ValueError):
            break
        if marker in "".join(part or "" for part in found.getname()):
            return found
    raise OSError(f"{path} holds no {marker} face")


@functools.cache
def font(path: str | None, size: int, weight: str, locale: str | None = None) -> ImageFont.FreeTypeFont:
    """A font at a size and named weight, switching to a system font for scripts
    the design font cannot set.

    ``weight`` is a named instance of a variable font ("Regular", "Bold"...); a
    static font ignores it.
    """
    script = script_of(locale)
    if script is None:
        found = ImageFont.truetype(str(path or bundled_font()), size)
    else:
        wanted, candidates = SCRIPTS[script]
        found = None
        heavy = weight.lower() in BOLD
        for regular, bold, marker in candidates:
            candidate = bold if heavy else regular
            if isinstance(marker, tuple):
                marker = marker[1] if heavy else marker[0]
            if not Path(candidate).exists():
                continue
            try:
                found = _face_in(candidate, size, marker)
                break
            except OSError:
                continue
        if found is None:
            raise MissingFont(
                f"no font on this machine can set {script} for {locale}; install {wanted}"
            )

    try:
        found.set_variation_by_name(weight)
    except (OSError, ValueError, AttributeError):
        # not a variable font, so it is already the weight its file says; or a
        # variable one that names its weights otherwise, where Bold is the safe heavy
        if script is not None and weight.lower() in BOLD:
            try:
                found.set_variation_by_name("Bold")
            except (OSError, ValueError, AttributeError):
                pass

    return found


Run = tuple[str, ImageFont.FreeTypeFont]


def _runs(words: str, path: str | None, size: int, weight: str, locale: str | None) -> list[Run]:
    """``words`` in stretches of one font each: a Hindi line holding "PDF" or
    ".docx" takes two, since the Devanagari font would draw those as boxes."""
    if script_of(locale) not in WITHOUT_LATIN:
        return [(words, font(path, size, weight, locale))]
    # split() on one group alternates: what is around the Latin, then the Latin
    return [(part, font(path, size, weight, None if index % 2 else locale))
            for index, part in enumerate(LATIN.split(words)) if part]


def _length(draw: ImageDraw.ImageDraw, runs: Sequence[Run]) -> float:
    return sum(draw.textlength(part, font=face) for part, face in runs)


def _draw(draw: ImageDraw.ImageDraw, x: float, top: float, runs: Sequence[Run], colour, centred=True) -> None:
    if len(runs) == 1:
        (words, face), = runs
        draw.text((x, top), words, font=face, fill=colour, anchor="ma" if centred else "la")
        return
    # on one baseline, under the tallest font
    baseline = top + max((face.getmetrics()[0] for _, face in runs), default=0)
    if centred:
        x -= _length(draw, runs) / 2
    for part, face in runs:
        draw.text((x, baseline), part, font=face, fill=colour, anchor="ls")
        x += draw.textlength(part, font=face)


def headline(
    canvas: Image.Image,
    lines: Sequence[str],
    layout: Layout,
    *,
    font_path: str | None = None,
    weights: Sequence[str] = ("Regular", "Bold"),
    locale: str | None = None,
    colour="white",
) -> None:
    """Draw centred headline lines, shrinking them until the widest fits.

    Line *i* uses ``weights[i]`` (the last weight repeats). Fitted rather than set
    at a fixed size, since the same sentence is a third longer in German.
    """
    if not lines:
        return
    width, height = canvas.size
    size = round(layout.headline_size * width)
    allowed = layout.headline_width * width
    line_weights = [weights[min(i, len(weights) - 1)] for i in range(len(lines))]
    draw = ImageDraw.Draw(canvas)

    def set_at(points: int) -> list[list[Run]]:
        return [_runs(line, font_path, points, weight, locale) for line, weight in zip(lines, line_weights)]

    rows = set_at(size)
    while size > 8 and max(_length(draw, runs) for runs in rows) > allowed:
        size -= 2
        rows = set_at(size)

    middle = layout.headline_middle * width
    y = layout.headline_top * height
    for runs in rows:
        _draw(draw, middle, y, runs, colour)
        y += size * layout.headline_leading


def line(
    canvas: Image.Image,
    words: str,
    centre: float,
    top: float,
    size: float,
    width: float,
    *,
    weight: str = "Regular",
    font_path: str | None = None,
    locale: str | None = None,
    colour="white",
    align: str = "centre",
    opacity: float = 1.0,
) -> float:
    """One line at ``size`` pixels, shrunk until it is no wider than ``width``,
    centred on ``centre`` (or starting there, with ``align="left"``), at
    ``opacity`` over what is there. Returns the size it was set at."""
    target = canvas
    if opacity < 1:
        canvas = Image.new("RGBA", target.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    points = max(8, round(size))
    runs = _runs(words, font_path, points, weight, locale)
    while points > 8 and _length(draw, runs) > width:
        points -= 1
        runs = _runs(words, font_path, points, weight, locale)
    _draw(draw, centre, top, runs, colour, centred=align == "centre")
    if canvas is not target:
        canvas.putalpha(canvas.getchannel("A").point(lambda a: round(a * opacity)))
        if target.mode == "RGBA":
            target.alpha_composite(canvas)
        else:
            target.paste(canvas, (0, 0), canvas)
    return points
