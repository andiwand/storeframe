"""Frames for a store video: the picture around the footage, with a hole for it.

For each beat of the design's ``video`` section this draws what a store
picture would be, with the beat's caption in the headline's place, but leaves
the device's screen transparent. ``video.json`` says where that screen is, so
ffmpeg can scale a recording into the box and put the overlay over it:

    ffmpeg -i clip.mp4 -i overlay-01-home.png -filter_complex "<filter from video.json>" out.mp4

No capture is needed. With no device (``device=None``) the footage fills most
of the canvas under a caption band, for stores that want nothing drawn around
an app preview. The end card is a still: the logo, the name, a line and, for
the free app, the line on what needs a purchase, set smaller and fainter
(``pro_size`` of the width, ``pro_weight``, ``pro_opacity``). With a
``start`` section a start card opens the video: the end card without that
line.

    "video": {
      "weights": ["Bold"],
      "beats": [{"name": "01-home", "screen": "01-recents", "seconds": 3,
                 "caption": {"en-US": "All your documents"}}, ...],
      "end": {"background": "blue", "drawing": "city", "seconds": 3,
              "line": {"en-US": "..."}, "pro_line": {"en-US": "Some tools need Pro."},
              "pro_size": 0.032, "pro_weight": "Regular", "pro_opacity": 0.75},
      "start": {"seconds": 1.2}
    }

A beat takes its background, chips and drawing from ``screen``, unless it
names its own. The beats form a gallery of their own, so a style's line runs
on from one beat to the next.
"""

from __future__ import annotations

import dataclasses
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image

from . import devices, drawings, logo, render, text
from .design import Design, Screen, screen_from
from .geometry import Box
from .layout import Layout
from .paint import gradient

# The sizes the stores take a portrait video at.
SIZES = {
    "play": (1080, 1920),           # YouTube Shorts / Play, 9:16
    "iphone": (886, 1920),          # App Store app preview, iPhone 6.9"
    "ipad": (1200, 1600),           # App Store app preview, iPad 13"
}

# With no device: a caption band on top, the footage below it.
BARE = Layout(headline_top=0.032, headline_size=0.062, headline_width=0.88, headline_leading=1.08,
              screen_top=0.098, screen_width=0.92, foot=0.022)
BARE_CORNER = 0.045                 # of the footage's width


@dataclass
class Overlay:
    name: str
    image: Image.Image              # RGBA, transparent where the footage goes
    screen: tuple[int, int, int, int]   # x, y, width, height: where to scale the footage to
    caption: list[str]
    seconds: float | None = None

    def ffmpeg_filter(self) -> str:
        """Recording as input 0, the overlay PNG as input 1."""
        x, y, w, h = self.screen
        width, height = self.image.size
        return (f"[0:v]scale={w}:{h},setsar=1,pad={width}:{height}:{x}:{y}:black[rec];"
                f"[rec][1:v]overlay=0:0,format=yuv420p")


def beats(design: Design) -> list[Screen]:
    """The video's beats as screens, their captions as headlines."""
    entries = design.video.get("beats") or []
    if not entries:
        raise ValueError("the design has no video beats (a \"video\": {\"beats\": [...]} section)")
    palette = design.chips
    screens = []
    for number, entry in enumerate(entries, 1):
        if "name" not in entry:
            raise ValueError(f"video beat {number} has no name")
        merged: dict[str, Any] = {}
        if "screen" in entry:
            try:
                base = design.screen(entry["screen"])
            except KeyError:
                raise ValueError(f"video beat {entry['name']}: no screen {entry['screen']!r}") from None
            merged.update(background=list(base.background), chips=base.chips, drawing=base.drawing)
        merged.update({k: v for k, v in entry.items() if k not in ("screen", "caption", "seconds")})
        merged["headline"] = entry.get("caption", {})
        screen = screen_from(merged, design.backgrounds, palette)
        screen.extra["seconds"] = entry.get("seconds")
        screens.append(screen)
    return screens


def even_box(box: Box) -> tuple[int, int, int, int]:
    """A box on even pixels that covers ``box``, as x, y, width, height (yuv420 wants even)."""
    x = math.floor(box[0] / 2) * 2
    y = math.floor(box[1] / 2) * 2
    w = math.ceil((box[2] - x) / 2) * 2
    h = math.ceil((box[3] - y) / 2) * 2
    return x, y, w, h


def overlay(
    design: Design,
    screen: Screen,
    *,
    size: tuple[int, int],
    kind: str,
    device: str | None,
    locale: str,
    recording_size: tuple[int, int] | None = None,
    order: int = 0,
    count: int = 1,
) -> Overlay:
    """One beat's overlay."""
    weights = tuple(design.video.get("weights", ("Bold",)))
    caption = design.lines(screen, locale)
    if device is None:
        return _bare(design, screen, size=size, locale=locale, recording_size=recording_size,
                     weights=weights)
    gallery = dataclasses.replace(design, screens=[screen])
    composed = render.compose(gallery, screen, kind=kind, device=device, locale=locale,
                              canvas_size=size, capture=None, capture_size=recording_size,
                              order=order, count=count, hole=True, weights=weights)
    return Overlay(screen.name, composed.image, even_box(composed.placed.screen), caption,
                   screen.extra.get("seconds"))


def _bare(design: Design, screen: Screen, *, size, locale, recording_size, weights) -> Overlay:
    layout = BARE.updated(design.layouts.get("video"))
    width, height = size
    aspect = (recording_size[0] / recording_size[1]) if recording_size else width / height
    top = layout.screen_top * height
    room = height * (1 - layout.foot) - top
    footage_width = min(layout.screen_width * width, room * aspect)
    footage_height = footage_width / aspect
    left = (width - footage_width) / 2
    x, y, w, h = even_box((left, top, left + footage_width, top + footage_height))

    canvas = gradient(size, *screen.background)
    # the hole a pixel inside the box, so its soft edge never shows past the footage
    render.punch(canvas, devices.screen_mask(size, None, (x + 1, y + 1, x + w - 1, y + h - 1), BARE_CORNER))
    caption = design.lines(screen, locale)
    text.headline(canvas, caption, layout, font_path=design.font, weights=weights, locale=locale)
    return Overlay(screen.name, canvas, (x, y, w, h), caption, screen.extra.get("seconds"))


def end_card(design: Design, *, size: tuple[int, int], locale: str, lite: bool = False,
             name: str | None = None) -> Image.Image:
    """The last frame: logo, name (``brand.name`` unless given), a line, and for
    the free app the Pro line. RGB."""
    end = design.video.get("end", {})
    first = design.screens[0].background if design.screens else ("#5b9be0", "#3a6fb8")
    canvas = gradient(size, *design.background(end.get("background"), first))
    width, height = size
    if end.get("drawing") == "city":
        # low houses only, so nothing runs behind the name
        pen = drawings.Pen(size, drawings.stroke_for(size))
        unit = width * 0.055
        drawings.skyline(pen, -unit, width + unit, height * 0.965, unit * 1.15, seed=5, tallest=4.4)
        drawings.cloud(pen, (width * 0.2, height * 0.16), unit * 1.3)
        drawings.sparkle(pen, (width * 0.85, height * 0.2), unit * 1.2)
        pen.ink(canvas)
    elif end.get("drawing"):
        # as if a phone stood in the middle, so the scene keeps to the sides
        drawings.draw(canvas, end["drawing"], (width * 0.30, height * 0.25, width * 0.70, height * 0.80))

    name = name or design.brand.get("name")
    line = design.text(end.get("line", design.brand.get("line")), locale)
    pro = design.text(end.get("pro_line"), locale) if lite else None
    mark = logo.load(design)

    icon = width * float(end.get("logo_width", 0.32))
    name_size, line_size = width * 0.075, width * 0.048
    pro_size = width * float(end.get("pro_size", 0.048))
    gap = width * 0.06
    block = ((icon + gap) if mark else 0) + (name_size * 1.25 if name else 0) \
        + (line_size * 1.3 if line else 0) + (line_size * 0.7 + pro_size * 1.3 if pro else 0)
    y = (height - block) / 2
    if mark:
        logo.paste(canvas, mark, width / 2, y, icon)
        y += icon + gap
    if name:
        text.line(canvas, name, width / 2, y, name_size, width * 0.86, weight="Bold",
                  font_path=design.font, locale=locale)
        y += name_size * 1.25
    if line:
        text.line(canvas, line, width / 2, y, line_size, width * 0.86, font_path=design.font, locale=locale)
        y += line_size * 1.3
    if pro:
        text.line(canvas, pro, width / 2, y + line_size * 0.7, pro_size, width * 0.86,
                  weight=end.get("pro_weight", "Regular"), font_path=design.font, locale=locale,
                  opacity=float(end.get("pro_opacity", 1.0)))
    return canvas.convert("RGB")


def write(
    design: Design,
    out: str | Path,
    *,
    size: tuple[int, int],
    kind: str,
    device: str | None,
    locale: str | None = None,
    recording_size: tuple[int, int] | None = None,
    screens: list[Screen] | None = None,
    lite: bool = False,
    end: bool = True,
    name: str | None = None,
) -> dict[str, Any]:
    """Write ``overlay-<beat>.png`` per beat, ``end.png`` and ``video.json`` into ``out``.

    ``name`` replaces ``brand.name`` on the start and end card, say for a Pro
    edition. Returns what ``video.json`` holds.
    """
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    locale = locale or design.fallback_locale
    screens = screens if screens is not None else beats(design)
    manifest: dict[str, Any] = {
        "size": list(size), "device": device or "none", "locale": locale,
        "inputs": "0: the recording, 1: the overlay PNG",
        "beats": [],
    }
    for order, screen in enumerate(screens):
        made = overlay(design, screen, size=size, kind=kind, device=device, locale=locale,
                       recording_size=recording_size, order=order, count=len(screens))
        path = out / f"overlay-{made.name}.png"
        made.image.save(path, optimize=True)
        x, y, w, h = made.screen
        manifest["beats"].append({
            "name": made.name, "overlay": path.name, "caption": made.caption, "seconds": made.seconds,
            "screen": {"x": x, "y": y, "w": w, "h": h},
            "ffmpeg_filter": made.ffmpeg_filter(),
        })
    if "start" in design.video and (design.brand or design.video.get("end")):
        card = end_card(design, size=size, locale=locale, lite=False, name=name)
        path = out / "start.png"
        card.save(path, optimize=True)
        manifest["start"] = {"image": path.name, "seconds": (design.video["start"] or {}).get("seconds")}
    if end and (design.brand or design.video.get("end")):
        card = end_card(design, size=size, locale=locale, lite=lite, name=name)
        path = out / "end.png"
        card.save(path, optimize=True)
        manifest["end"] = {"image": path.name, "seconds": design.video.get("end", {}).get("seconds")}
    (out / "video.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
                                    encoding="utf-8")
    return manifest
