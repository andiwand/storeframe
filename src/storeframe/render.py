"""Compose one store picture: background, drawing, decorations, device, headline."""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

from . import devices, drawings, styles, text
from .design import Design, Screen
from .layout import Layout
from .paint import gradient
from .platforms import FEATURE_GRAPHIC


def resolve(design: Design, style: styles.Style, kind: str) -> tuple[Layout, dict]:
    """The layout and style parameters for a device kind, with the design's overrides."""
    layout = style.layout_for(kind).updated(design.layouts.get(kind))
    params = style.params_for(kind)
    params.update(design.params.get(kind, {}))
    return layout, params


@dataclass
class Composed:
    """A composed picture, RGBA, and where its device's screen is."""
    image: Image.Image
    placed: devices.Placed


def compose(
    design: Design,
    screen: Screen,
    *,
    kind: str,
    device: devices.Device | str,
    locale: str,
    canvas_size: tuple[int, int],
    capture: Image.Image | None,
    capture_size: tuple[int, int] | None = None,
    order: int | None = None,
    count: int | None = None,
    hole: bool = False,
    weights: tuple[str, ...] | None = None,
) -> Composed:
    """Everything a screenshot is, kept RGBA. With ``hole`` the screen is left
    transparent (for footage to show through) instead of showing a capture."""
    style = styles.get(design.style)
    layout, params = resolve(design, style, kind)
    device = devices.get(device)
    if capture is not None:
        capture_size = capture.size
    elif capture_size is None:
        capture_size = (round(device.aspect * 10000), 10000)

    canvas = gradient(canvas_size, *screen.background)
    ctx = styles.Context(design=design, screen=screen, kind=kind, locale=locale,
                         order=design.order(screen) if order is None else order,
                         count=len(design.screens) if count is None else count,
                         layout=layout, params=params)
    if screen.drawing:
        body = devices.place(canvas_size, capture_size, device, layout).body
        drawings.draw(canvas, screen.drawing, body, seed=ctx.order + 1)
    style.under(canvas, ctx)
    ctx.placed = devices.draw(canvas, capture, device, layout, capture_size=capture_size)
    if hole:
        punch(canvas, devices.screen_mask(canvas_size, device, ctx.placed.screen))
    style.over(canvas, ctx)
    text.headline(canvas, design.lines(screen, locale), layout, font_path=design.font,
                  weights=weights or design.weights, locale=locale)
    return Composed(canvas, ctx.placed)


def punch(canvas: Image.Image, mask: Image.Image) -> None:
    """Make ``canvas`` transparent where ``mask`` is set."""
    from PIL import ImageChops

    canvas.putalpha(ImageChops.subtract(canvas.getchannel("A"), mask))


def screenshot(
    capture: Image.Image,
    design: Design,
    screen: Screen | str,
    *,
    kind: str,
    device: devices.Device | str,
    locale: str | None = None,
    canvas_size: tuple[int, int] | None = None,
) -> Image.Image:
    """One framed store screenshot, as RGB.

    ``kind`` picks the layout (``phone``, ``tablet``, ``iphone``, ``ipad``),
    ``device`` the drawn body, and ``canvas_size`` the output size (default: the
    capture's own size).
    """
    if isinstance(screen, str):
        screen = design.screen(screen)
    composed = compose(design, screen, kind=kind, device=device,
                       locale=locale or design.fallback_locale,
                       canvas_size=canvas_size or capture.size, capture=capture)
    return composed.image.convert("RGB")


def feature_graphic(
    capture: Image.Image,
    design: Design,
    screen: Screen | str,
    *,
    device: devices.Device | str = "pixel-pro",
    locale: str | None = None,
    canvas_size: tuple[int, int] = FEATURE_GRAPHIC,
) -> Image.Image:
    """Google Play's landscape feature graphic in the 0.1 layout: headline left,
    one phone right. ``banners.feature_graphic`` draws the two-phone banner."""
    if isinstance(screen, str):
        screen = design.screen(screen)
    locale = locale or design.fallback_locale
    style = styles.get(design.style)
    layout = style.feature_layout.updated(design.layouts.get("feature"))
    params = dict(style.feature_params)
    params.update(design.params.get("feature", {}))

    canvas = gradient(canvas_size, *screen.background)
    ctx = styles.Context(design=design, screen=screen, kind="feature", locale=locale,
                         order=design.order(screen), count=len(design.screens),
                         layout=layout, params=params)
    style.feature_under(canvas, ctx)
    ctx.placed = devices.draw(canvas, capture, device, layout)
    style.feature_over(canvas, ctx)
    text.headline(canvas, design.lines(screen, locale), layout, font_path=design.font,
                  weights=design.weights, locale=locale)

    return canvas.convert("RGB")
