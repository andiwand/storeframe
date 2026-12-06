"""The tabs layout with line drawings in place of the dashed lines.

The device off-centre to the right and coloured tabs running off the left
edge, as in ``tabs``; behind them each screen's ``drawing`` (a city, sound
waves, a page and pencil...) in thin lines a shade lighter than the
background. See ``storeframe.drawings`` for the drawings there are.
"""

from __future__ import annotations

from PIL import Image

from .base import Context
from .tabs import TabsStyle


class SketchStyle(TabsStyle):
    name = "sketch"

    def under(self, canvas: Image.Image, ctx: Context) -> None:
        """Nothing besides the screen's drawing, which every style gets."""

    def feature_under(self, canvas: Image.Image, ctx: Context) -> None:
        pass
