"""The app's logo, for banners and the video's end card."""

from __future__ import annotations

from PIL import Image

from .design import Design
from .geometry import squircle, stencil

# An app icon's corner, of its width, when the file is a full square
ICON_CORNER = 0.225


def load(design: Design) -> Image.Image | None:
    """The logo the design's ``brand`` names, RGBA. A square icon with opaque
    corners (an App Store icon is one) gets rounded corners."""
    name = design.brand.get("logo")
    if not name:
        return None
    path = design.file(name)
    if not path.exists():
        raise FileNotFoundError(f"logo {path} not found")
    with Image.open(path) as found:
        image = found.convert("RGBA")
    corner = design.brand.get("logo_corner")
    if corner is None:
        corner = ICON_CORNER if image.getpixel((0, 0))[3] == 255 else 0.0
    if corner:
        size = image.size
        mask = stencil(size, squircle((0, 0, size[0], size[1]), corner * size[0], 5.0))
        image.putalpha(Image.composite(image.getchannel("A"), Image.new("L", size, 0), mask))
    return image


def paste(canvas: Image.Image, logo: Image.Image, centre: float, top: float, height: float) -> None:
    width = round(logo.width * height / logo.height)
    fitted = logo.resize((width, round(height)), Image.LANCZOS)
    canvas.alpha_composite(fitted, (round(centre - width / 2), round(top)))
