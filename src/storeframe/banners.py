"""Banners: one composition at the sizes the stores take, and In-App Event media.

The banner is two phones (by default the first two screens of the design's
``banner`` section, say home and edit), the logo, the app's name and one line,
on the banner's background with a line drawing behind. Its key art keeps to
each format's safe area; the background and drawing run to the edges.

    "brand":  {"name": "OpenDocument Reader", "logo": "icon.png",
               "line": {"en-US": "Read, edit and listen to your documents."}},
    "banner": {"screens": ["01-recents", "04-edit"], "background": "blue"},
    "event":  {"screens": ["01-recents", "04-edit", "03-sheet"], "background": "blue"}

Apple's In-App Event media take no text, logos, borders or gradients, so the
event card (16:9) and details page (9:16) are phones on a flat colour with the
drawings behind, and leave their lower part clear for the event's own text.

Every picture is RGB, without alpha.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from PIL import Image

from . import devices, drawings, logo, text
from .design import Design
from .drawings import Pen
from .geometry import Box
from .layout import Layout
from .paint import gradient, rgb


@dataclass(frozen=True)
class Format:
    name: str               # output file name, without extension
    size: tuple[int, int]
    safe: Box               # where the key art must stay, in pixels
    extension: str = "png"
    title: str = ""


# Sizes and safe areas from Apple's creative asset specifications and Play
# Console Help, read 6 Dec 2026.
FORMATS: dict[str, Format] = {f.name: f for f in (
    Format("featureGraphic", (1024, 500), (40, 36, 984, 464),
           title="Google Play feature graphic"),
    Format("productPageHeader", (3840, 1646), (1097, 493, 1097 + 1646, 493 + 661),
           title="App Store product page header (21:9)"),
    Format("searchResult", (3840, 2560), (836, 765, 836 + 2168, 765 + 1030),
           title="App Store search result image (3:2)"),
    Format("universal", (5244, 2950), (1921, 660, 1921 + 1402, 660 + 962),
           title="App Store universal image (16:9), for the header and search results"),
)}

EVENT_CARD = (3840, 2160)       # Apple takes 1920x1080 to 3840x2160
EVENT_DETAIL = (2160, 3840)     # and 1080x1920 to 2160x3840


def phone(canvas: Image.Image, capture: Image.Image, device: str, left: float, top: float,
          width: float) -> devices.Placed:
    """A phone whose screen is ``width`` pixels wide with its top left at (left, top)."""
    w, h = canvas.size
    layout = Layout(screen_left=left / w, screen_top=top / h, screen_width=width / w, foot=-10.0)
    return devices.draw(canvas, capture, device, layout)


def body_height(device: str, capture: Image.Image, screen_width: float) -> float:
    found = devices.get(device)
    return screen_width * (capture.height / capture.width + 2 * found.bezel)


def _screen_width_for(device: str, capture: Image.Image, height: float) -> float:
    found = devices.get(device)
    return height / (capture.height / capture.width + 2 * found.bezel)


def banner(
    design: Design,
    shots: Sequence[Image.Image],
    fmt: Format | str,
    *,
    device: str = "pixel-pro",
    locale: str | None = None,
) -> Image.Image:
    """The banner at one format: phones right, logo, name and line left."""
    if isinstance(fmt, str):
        fmt = FORMATS[fmt]
    if len(shots) < 1:
        raise ValueError("a banner needs at least one capture")
    locale = locale or design.fallback_locale
    settings = design.banner
    first = design.screens[0].background if design.screens else ("#5b9be0", "#3a6fb8")
    canvas = gradient(fmt.size, *design.background(settings.get("background"), first))
    x0, y0, x1, y1 = fmt.safe
    _box_w, box_h = x1 - x0, y1 - y0

    # the phones, in the right part of the safe area: the front one full height,
    # the one behind a little lower and smaller, half hidden
    found = devices.get(device)
    front_w = _screen_width_for(device, shots[-1], box_h)
    front_left = x1 - front_w * (1 + found.bezel)
    front_top = y0 + front_w * found.bezel
    places = []
    if len(shots) > 1:
        back_w = _screen_width_for(device, shots[0], box_h * 0.86)
        back_left = front_left - back_w * 0.70
        back_top = y1 - body_height(device, shots[0], back_w) + back_w * found.bezel
        places.append((shots[0], back_left, back_top, back_w))
    places.append((shots[-1], front_left, front_top, front_w))
    phones_left = places[0][1] - places[0][3] * found.bezel

    _banner_drawing(canvas, fmt, settings.get("drawing", "city"), (phones_left, y0, x1, y1))
    for capture, left, top, width in places:
        phone(canvas, capture, device, left, top, width)

    # the copy, centred in what the phones leave of the safe area
    column = (x0, phones_left - box_h * 0.08)
    centre, room = (column[0] + column[1]) / 2, column[1] - column[0]
    name = design.brand.get("name")
    line = design.text(settings.get("line", design.brand.get("line")), locale)
    mark = logo.load(design)
    icon, name_size, line_size = box_h * 0.34, box_h * 0.135, box_h * 0.075
    gap = box_h * 0.07
    block = ((icon + gap) if mark else 0) + (name_size * 1.2 if name else 0) + (line_size * 1.2 if line else 0)
    y = y0 + (box_h - block) / 2
    if mark:
        logo.paste(canvas, mark, centre, y, icon)
        y += icon + gap
    if name:
        text.line(canvas, name, centre, y, name_size, room, weight="Bold", font_path=design.font,
                  locale=locale)
        y += name_size * 1.2
    if line:
        text.line(canvas, line, centre, y, line_size, room, font_path=design.font, locale=locale)

    return canvas.convert("RGB")


def _banner_drawing(canvas: Image.Image, fmt: Format, scene: str | None, phones: Box) -> None:
    """The drawing around the safe area: a skyline on the ground, motifs either side."""
    if not scene:
        return
    if scene not in drawings.SCENES:
        raise ValueError(f"unknown banner drawing {scene!r}; one of {', '.join(drawings.SCENES)}, "
                         "or false for none")
    width, height = canvas.size
    x0, y0, x1, y1 = fmt.safe
    unit = (y1 - y0) * 0.11
    pen = Pen(canvas.size, max(1.5, (y1 - y0) * 0.0045))
    ground = min(height - unit * 0.6, y1 + (height - y1) * 0.55)
    if scene == "city":
        drawings.skyline(pen, -unit, width + unit, ground, unit, seed=11, tallest=4.4)
    else:
        pen.line([(-unit, ground), (width + unit, ground)])
    # motifs in the free band above the copy and to the far sides
    left_x = x0 + (phones[0] - x0) * 0.10
    drawings.page(pen, (left_x, y0 + unit * 1.6), unit * 1.1, pencil=True)
    drawings.sparkle(pen, (x0 + (phones[0] - x0) * 0.88, y0 + unit * 1.0), unit * 1.3)
    drawings.speaker(pen, (x1 + unit * 2.2, y0 + (y1 - y0) * 0.35), unit * 1.2)
    drawings.sparkle(pen, (x1 + unit * 1.6, y0 + (y1 - y0) * 0.80), unit)
    if x0 > unit * 6:
        # room outside the safe area (Apple's formats): more of the same, further out
        drawings.new_page(pen, (x0 * 0.55, y0 + (y1 - y0) * 0.30), unit * 1.6)
        drawings.gear(pen, (width - x0 * 0.45, y0 + (y1 - y0) * 0.25), unit * 1.8)
        drawings.sparkle(pen, (x0 * 0.25, y0 + (y1 - y0) * 0.05), unit * 1.2)
        drawings.moon(pen, (width - x0 * 0.2, y0 + (y1 - y0) * 0.75), unit * 0.9)
    pen.ink(canvas)


# -- In-App Event media ----------------------------------------------------------

def _flat(design: Design, size: tuple[int, int]) -> Image.Image:
    settings = design.event
    first = design.screens[0].background if design.screens else ("#5b9be0", "#3a6fb8")
    colour = design.background(settings.get("background"), first)[0]
    return Image.new("RGBA", size, rgb(colour) + (255,))


def event_card(design: Design, shots: Sequence[Image.Image], *, device: str = "iphone-pro-max") -> Image.Image:
    """16:9: the second screen large in the middle, the first and third either side.
    No text, logo, border or gradient; the lowest part stays clear for Apple's text."""
    if len(shots) != 3:
        raise ValueError("an event card takes three captures")
    canvas = _flat(design, EVENT_CARD)
    width, height = EVENT_CARD
    pen = Pen(EVENT_CARD, width * 0.0016)
    unit = width * 0.030
    drawings.skyline(pen, -0.02 * width, 1.02 * width, 0.86 * height, unit, seed=154, tallest=4.4)
    drawings.page(pen, (0.055 * width + 1.3 * unit, 0.12 * height + 1.7 * unit), unit * 1.65, pencil=True)
    drawings.new_page(pen, (0.165 * width + unit, 0.34 * height + 1.1 * unit), unit * 1.3)
    drawings.sparkle(pen, (0.245 * width, 0.12 * height), unit * 1.3)
    drawings.gear(pen, (0.775 * width, 0.16 * height), unit * 1.8)
    drawings.speaker(pen, (0.875 * width, 0.36 * height), unit * 2.0)
    drawings.sparkle(pen, (0.94 * width, 0.12 * height), unit)
    pen.ink(canvas, 110 / 255)

    first, middle, third = shots
    phone(canvas, first, device, 0.270 * width, 0.230 * height, 0.165 * width)
    phone(canvas, third, device, 0.565 * width, 0.230 * height, 0.165 * width)
    phone(canvas, middle, device, 0.405 * width, 0.100 * height, 0.190 * width)
    return canvas.convert("RGB")


def event_detail(design: Design, shots: Sequence[Image.Image], *, device: str = "iphone-pro-max") -> Image.Image:
    """9:16: the second screen large, with the drawings around it."""
    if len(shots) < 2:
        raise ValueError("an event detail takes the event's captures; it shows the second")
    canvas = _flat(design, EVENT_DETAIL)
    width, height = EVENT_DETAIL
    pen = Pen(EVENT_DETAIL, width * 0.0028)
    unit = width * 0.060
    drawings.skyline(pen, -0.02 * width, 1.02 * width, 0.66 * height, unit, seed=541, tallest=4.4)
    drawings.page(pen, (0.06 * width + 1.75 * unit, 0.08 * height + 2.0 * unit), unit * 1.85)
    drawings.gear(pen, (0.86 * width, 0.10 * height), unit * 1.85)
    drawings.speaker(pen, (0.83 * width, 0.33 * height), unit * 1.85)
    drawings.new_page(pen, (0.07 * width + 1.0 * unit, 0.36 * height + 1.3 * unit), unit * 1.5)
    drawings.sparkle(pen, (0.32 * width, 0.05 * height), unit * 1.2)
    drawings.sparkle(pen, (0.92 * width, 0.47 * height), unit * 0.85)
    pen.ink(canvas, 110 / 255)

    phone(canvas, shots[1], device, 0.20 * width, 0.085 * height, 0.60 * width)
    return canvas.convert("RGB")


DRAWERS: dict[str, Callable[..., Image.Image]] = {
    "eventCard": event_card,
    "eventDetail": event_detail,
}
