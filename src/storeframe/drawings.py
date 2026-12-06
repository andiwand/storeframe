"""Thin line drawings behind the device: a city, sound waves, a page and pencil...

A drawing is quiet line art in a lighter shade of the picture's own background
(white at low opacity), set behind the device so the device and the tabs cover
parts of it. A screen names one with its ``drawing`` key; the ``sketch`` style
is the tabs layout with these in place of the dashed lines, but every style
draws a screen's drawing.

Motifs work in pixels around a unit size, so they keep their shape on any
canvas. Scenes place motifs around where the device stands: in the margin
beside it, low and high, and peeking out from behind its far edge.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from PIL import Image, ImageDraw

from .geometry import Box, Point

# How strongly the lines show: white at this opacity over the background.
INK = 0.42
SUPERSAMPLE = 2


class Pen:
    """Thin lines on a mask larger than the canvas, shrunk for smooth edges."""

    def __init__(self, size: tuple[int, int], stroke: float):
        self.size = size
        self.mask = Image.new("L", (size[0] * SUPERSAMPLE, size[1] * SUPERSAMPLE), 0)
        self.draw = ImageDraw.Draw(self.mask)
        self.stroke = max(1, round(stroke * SUPERSAMPLE))

    def line(self, points: Sequence[Point], closed: bool = False) -> None:
        if closed:
            points = [*points, points[0]]
        big = [(x * SUPERSAMPLE, y * SUPERSAMPLE) for x, y in points]
        self.draw.line(big, fill=255, width=self.stroke, joint="curve")
        radius = self.stroke / 2
        for x, y in (big[0], big[-1]):
            self.draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=255)

    def box(self, left: float, top: float, right: float, bottom: float) -> None:
        self.line([(left, top), (right, top), (right, bottom), (left, bottom)], closed=True)

    def arc(self, centre: Point, radius: float, start: float, end: float, steps: int = 48) -> None:
        """An arc of a circle, angles in degrees clockwise from three o'clock."""
        self.line(circle_points(centre, radius, start, end, steps))

    def ink(self, canvas: Image.Image, opacity: float = INK) -> None:
        mask = self.mask.resize(self.size, Image.LANCZOS)
        layer = Image.new("RGBA", self.size, (255, 255, 255, 0))
        layer.putalpha(mask.point(lambda level: round(level * opacity)))
        canvas.alpha_composite(layer)


def circle_points(centre: Point, radius: float, start: float, end: float, steps: int = 48) -> list[Point]:
    return [(centre[0] + radius * math.cos(math.radians(start + (end - start) * i / steps)),
             centre[1] + radius * math.sin(math.radians(start + (end - start) * i / steps)))
            for i in range(steps + 1)]


# -- motifs --------------------------------------------------------------------
# Each takes the pen, where it goes (a centre, or a ground line) and a unit in
# pixels about a fifth of the motif's size.

def skyline(pen: Pen, left: float, right: float, ground: float, unit: float, seed: int = 1,
            tallest: float = 6.0, gaps: Sequence[float] = (0.15, 0.3, 0.5)) -> None:
    """Houses and towers on one ground line, some with rows of window panes."""
    rng = random.Random(seed)
    pen.line([(left, ground), (right, ground)])
    x = left + unit * 0.4
    heights = [h for h in (1.2, 1.8, 2.6, 3.4, 4.4, 5.4, 6.4, 8.0, 9.5, 11.0) if h <= tallest]
    while x < right - unit:
        width = unit * rng.choice((0.8, 1.0, 1.3, 1.6))
        height = unit * rng.choice(heights)
        if x + width > right:
            break
        top = ground - height
        if rng.random() < 0.3:
            pen.line([(x, ground), (x, top), (x + width / 2, top - unit * 0.6), (x + width, top),
                      (x + width, ground)])
        else:
            pen.line([(x, ground), (x, top), (x + width, top), (x + width, ground)])
            if height > unit * 3.5 and rng.random() < 0.5:
                # a mast on a tall tower
                pen.line([(x + width / 2, top), (x + width / 2, top - unit * 0.7)])
        if height > unit * 2 and rng.random() < 0.7:
            rows = int(height / (unit * 0.7)) - 1
            pane = width * 0.16
            for row in range(rows):
                y = top + unit * 0.55 * (row + 1)
                for column in (0.24, 0.60):
                    pen.box(x + width * column, y, x + width * column + pane, y + pane)
        x += width + unit * rng.choice(gaps)


def tree(pen: Pen, x: float, ground: float, unit: float) -> None:
    """A round tree on a trunk."""
    pen.line([(x, ground), (x, ground - unit * 1.1)])
    pen.arc((x, ground - unit * 1.75), unit * 0.65, 0, 360)


def page(pen: Pen, centre: Point, unit: float, rows: int = 4, pencil: bool = False) -> Box:
    """A page with a folded corner and lines of text; a pencil across it if asked."""
    width, height, fold = unit * 1.6, unit * 2.1, unit * 0.45
    left, top = centre[0] - width / 2, centre[1] - height / 2
    right, bottom = left + width, top + height
    pen.line([(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)],
             closed=True)
    pen.line([(right - fold, top), (right - fold, top + fold), (right, top + fold)])
    for row in range(rows):
        share = (0.62, 0.75, 0.75, 0.5, 0.7, 0.4)[row % 6]
        y = top + height * (0.32 + row * 0.6 / max(rows, 1))
        pen.line([(left + width * 0.16, y), (left + width * (0.16 + share * 0.7), y)])
    if pencil:
        pencil_at(pen, (left + width * 0.62, top + height * 0.86), unit)
    return (left, top, right, bottom)


def pencil_at(pen: Pen, tip: Point, unit: float, angle: float = -50) -> None:
    """A pencil with its tip at ``tip``, running up and to the right."""
    length, thick = unit * 1.5, unit * 0.18
    dx, dy = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    nx, ny = -dy, dx

    def at(along: float, across: float) -> Point:
        return (tip[0] + dx * along + nx * across, tip[1] + dy * along + ny * across)

    cone = thick * 1.6
    pen.line([at(0, 0), at(cone, thick / 2), at(length, thick / 2), at(length, -thick / 2),
              at(cone, -thick / 2)], closed=True)
    pen.line([at(cone, thick / 2), at(cone, -thick / 2)])
    pen.line([at(length - thick * 1.2, thick / 2), at(length - thick * 1.2, -thick / 2)])


def new_page(pen: Pen, centre: Point, unit: float) -> None:
    """A blank page with a plus, for a new document."""
    width, height = unit * 1.3, unit * 1.7
    pen.box(centre[0] - width / 2, centre[1] - height / 2, centre[0] + width / 2, centre[1] + height / 2)
    arm = unit * 0.3
    pen.line([(centre[0] - arm, centre[1]), (centre[0] + arm, centre[1])])
    pen.line([(centre[0], centre[1] - arm), (centre[0], centre[1] + arm)])


def stack(pen: Pen, centre: Point, unit: float) -> None:
    """Three pages fanned out, for a pile of office files."""
    for step, shift in enumerate((-0.35, 0.0, 0.35)):
        width, height = unit * 1.3, unit * 1.7
        x, y = centre[0] + shift * unit * 1.2, centre[1] - shift * unit * 0.8
        if step < 2:
            # only the edges that show past the page in front
            pen.line([(x - width / 2, y - height / 2 + unit * 0.3), (x - width / 2, y - height / 2),
                      (x + width / 2, y - height / 2), (x + width / 2, y + height / 2 - unit * 0.55)])
        else:
            page(pen, (x, y), unit * 0.82, rows=3)


def sheet(pen: Pen, centre: Point, unit: float, columns: int = 4, rows: int = 5) -> None:
    """A grid of cells with a header row and one cell picked out."""
    width, height = unit * 2.2, unit * 2.4
    left, top = centre[0] - width / 2, centre[1] - height / 2
    pen.box(left, top, left + width, top + height)
    for column in range(1, columns):
        x = left + width * column / columns
        pen.line([(x, top), (x, top + height)])
    for row in range(1, rows):
        y = top + height * row / rows
        pen.line([(left, y), (left + width, y)])
    # the selected cell, drawn again just outside its borders
    cell_w, cell_h = width / columns, height / rows
    x, y = left + cell_w * 2, top + cell_h * 2
    inset = unit * 0.06
    pen.box(x - inset, y - inset, x + cell_w + inset, y + cell_h + inset)


def marker(pen: Pen, centre: Point, unit: float) -> None:
    """A page with two lines struck through by a highlighter, and the marker."""
    left, top, right, bottom = page(pen, centre, unit, rows=4)
    height = bottom - top
    for row in (1, 3):
        y = top + height * (0.32 + row * 0.15)
        pen.box(left + unit * 0.2, y - unit * 0.12, right - unit * 0.35, y + unit * 0.12)
    pencil_at(pen, (right - unit * 0.1, bottom - unit * 0.25), unit * 0.9, angle=-35)


def speaker(pen: Pen, centre: Point, unit: float, facing: int = 1) -> None:
    """A loudspeaker sending three waves out."""
    x, y = centre
    s = unit * 0.5
    pen.line([(x - s * facing, y - s * 0.5), (x - s * 0.4 * facing, y - s * 0.5), (x, y - s),
              (x, y + s), (x - s * 0.4 * facing, y + s * 0.5), (x - s * facing, y + s * 0.5)], closed=True)
    start, end = (-40, 40) if facing > 0 else (140, 220)
    for ring in (1, 2, 3):
        pen.arc((x, y), unit * 0.45 * ring, start, end, steps=24)


def waveform(pen: Pen, centre: Point, unit: float, bars: int = 9, seed: int = 3) -> None:
    """Upright bars of a sound wave, tall in the middle."""
    rng = random.Random(seed)
    gap = unit * 0.32
    for bar in range(bars):
        x = centre[0] + (bar - (bars - 1) / 2) * gap
        envelope = math.sin(math.pi * (bar + 0.5) / bars)
        half = unit * (0.25 + 1.4 * envelope * rng.uniform(0.55, 1.0))
        pen.line([(x, centre[1] - half), (x, centre[1] + half)])


def gear(pen: Pen, centre: Point, unit: float, teeth: int = 8) -> None:
    outer, inner = unit * 0.55, unit * 0.42
    points = []
    for tooth in range(teeth):
        base = 2 * math.pi * tooth / teeth
        for offset, radius in ((-0.17, inner), (-0.11, outer), (0.11, outer), (0.17, inner)):
            angle = base + offset * 2 * math.pi / teeth * 2.2
            points.append((centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle)))
    pen.line(points, closed=True)
    pen.arc(centre, unit * 0.18, 0, 360)


def sparkle(pen: Pen, centre: Point, unit: float) -> None:
    """A four-pointed star."""
    x, y, r, waist = centre[0], centre[1], unit * 0.35, unit * 0.08
    pen.line([(x, y - r), (x + waist, y - waist), (x + r, y), (x + waist, y + waist), (x, y + r),
              (x - waist, y + waist), (x - r, y), (x - waist, y - waist)], closed=True)


def moon(pen: Pen, centre: Point, unit: float) -> None:
    """A crescent: the part of one circle left outside another."""
    radius = unit
    cut_centre, cut_radius = (centre[0] + radius * 0.5, centre[1] - radius * 0.3), radius * 0.88
    outer = [p for p in circle_points(centre, radius, 0, 360, 180)
             if math.dist(p, cut_centre) >= cut_radius]
    inner = [p for p in circle_points(cut_centre, cut_radius, 0, 360, 180)
             if math.dist(p, centre) <= radius]
    # each list is one run, possibly split where the circle starts; join them up
    outer = _run(outer, centre, radius)
    inner = _run(inner, cut_centre, cut_radius)
    if math.dist(outer[-1], inner[0]) > math.dist(outer[-1], inner[-1]):
        inner.reverse()
    pen.line(outer + inner, closed=True)


def _run(points: list[Point], centre: Point, radius: float) -> list[Point]:
    """Points of one arc in order along it, even if the arc crosses angle zero."""
    if len(points) < 3:
        return points
    step = 2 * math.pi * radius / 180 * 1.5
    for index in range(1, len(points)):
        if math.dist(points[index - 1], points[index]) > step:
            return points[index:] + points[:index]
    return points


def magnifier(pen: Pen, centre: Point, unit: float) -> None:
    pen.arc(centre, unit * 0.6, 0, 360)
    reach = unit * 0.6 / math.sqrt(2)
    pen.line([(centre[0] + reach, centre[1] + reach), (centre[0] + unit * 1.25, centre[1] + unit * 1.25)])


def cloud(pen: Pen, centre: Point, unit: float) -> None:
    """A small cloud: three bumps on a flat base."""
    x, y = centre
    base = y + unit * 0.35
    pen.line([(x - unit * 1.1, base), (x + unit * 1.1, base)])
    pen.arc((x - unit * 0.6, base - unit * 0.05), unit * 0.4, 180, 270, 16)
    pen.arc((x, base - unit * 0.35), unit * 0.6, 200, 340, 24)
    pen.arc((x + unit * 0.65, base - unit * 0.05), unit * 0.4, 270, 360, 16)


MOTIFS: dict[str, Callable[..., None]] = {
    "page": lambda pen, at, unit: page(pen, at, unit),
    "edit": lambda pen, at, unit: page(pen, at, unit, pencil=True),
    "new": new_page,
    "stack": stack,
    "sheet": sheet,
    "marker": marker,
    "speaker": speaker,
    "waveform": waveform,
    "gear": gear,
    "sparkle": sparkle,
    "moon": moon,
    "magnifier": magnifier,
    "cloud": cloud,
}


# -- scenes --------------------------------------------------------------------

@dataclass(frozen=True)
class Stage:
    """Where a scene may draw: the canvas and the device standing on it."""
    size: tuple[int, int]
    body: Box               # the device's outline box; the drawing goes behind it

    @property
    def unit(self) -> float:
        return self.size[0] * 0.055

    def left(self, share: float) -> float:
        """A point across the margin left of the device (0 the edge, 1 the device)."""
        return self.body[0] * share

    def right(self, share: float) -> float:
        """Across the margin right of the device (0 the device, 1 the edge)."""
        return self.body[2] + (self.size[0] - self.body[2]) * share

    def down(self, share: float) -> float:
        return self.size[1] * share


def _city(pen: Pen, stage: Stage, seed: int) -> None:
    width, _height = stage.size
    u = stage.unit
    ground = stage.down(0.965)
    pen.line([(-u, ground), (width + u, ground)])
    # a close-packed cluster in the margin beside the device, low houses past it
    skyline(pen, -u * 0.6, stage.body[0] + u * 2, ground, u * 1.15, seed=seed, tallest=11.0, gaps=(0.1, 0.2))
    skyline(pen, stage.body[0] + u * 2, width + u, ground, u * 1.15, seed=seed + 7, tallest=4.4)
    cloud(pen, (stage.left(0.50), stage.down(0.27)), u * 1.3)
    sparkle(pen, (stage.right(0.6), stage.down(0.30)), u * 1.2)


def _motif(name: str, low: float = 0.80, high: str | None = "sparkle", far: str | None = None):
    """A scene with one large motif low in the near margin, a small one high up and
    one half behind the device's far edge."""
    def scene(pen: Pen, stage: Stage, seed: int) -> None:
        u = stage.unit
        MOTIFS[name](pen, (stage.left(0.52), stage.down(low)), u * 2.0)
        if high:
            MOTIFS[high](pen, (stage.left(0.48), stage.down(0.29)), u * (1.4 if high == "sparkle" else 1.3))
        if far:
            MOTIFS[far](pen, (stage.right(0.75), stage.down(0.31)), u * 1.5)
        else:
            sparkle(pen, (stage.right(0.6), stage.down(0.30)), u * 1.2)
    return scene


def _sound(pen: Pen, stage: Stage, seed: int) -> None:
    u = stage.unit
    middle = stage.down(0.58)
    # waves running in behind the device from both sides, as on the old read-aloud picture
    waveform(pen, (stage.body[0] - u * 0.9, middle), u * 1.8, bars=9, seed=seed)
    waveform(pen, (stage.body[2] + u * 0.9, middle), u * 1.8, bars=9, seed=seed + 1)
    speaker(pen, (stage.left(0.45), stage.down(0.85)), u * 2.0)
    sparkle(pen, (stage.left(0.48), stage.down(0.29)), u * 1.4)


def _dark(pen: Pen, stage: Stage, seed: int) -> None:
    u = stage.unit
    moon(pen, (stage.left(0.50), stage.down(0.29)), u * 1.3)
    rng = random.Random(seed)
    for x, y, size in ((0.25, 0.78, 1.3), (0.72, 0.85, 1.0), (0.40, 0.93, 0.8)):
        sparkle(pen, (stage.left(x), stage.down(y + rng.uniform(-0.01, 0.01))), u * size)
    sparkle(pen, (stage.right(0.6), stage.down(0.30)), u * 1.1)


SCENES: dict[str, Callable[[Pen, Stage, int], None]] = {
    "city": _city,
    "sound": _sound,
    "edit": _motif("edit", far="page"),
    "new": _motif("new", high="new", far="stack"),
    "sheet": _motif("sheet", far="gear"),
    "pdf": _motif("marker", far="page"),
    "office": _motif("stack", far="page"),
    "search": _motif("magnifier", high="page"),
    "settings": _motif("gear"),
    "dark": _dark,
}


def stroke_for(size: tuple[int, int]) -> float:
    return max(1.5, size[0] * 0.0024)


def draw(canvas: Image.Image, name: str, body: Box, seed: int = 1, opacity: float = INK) -> None:
    """Draw the scene ``name`` onto ``canvas`` (RGBA), around a device at ``body``."""
    try:
        scene = SCENES[name]
    except KeyError:
        raise ValueError(f"unknown drawing {name!r}; one of {', '.join(SCENES)}") from None
    pen = Pen(canvas.size, stroke_for(canvas.size))
    scene(pen, Stage(canvas.size, body), seed)
    pen.ink(canvas, opacity)
